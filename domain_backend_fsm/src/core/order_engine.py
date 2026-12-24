"""Pure Functional Core implementation of the Order Escrow FSM.

UNTRUSTED ZONE (AI-editable under strict Vericoding gates).
All transitions are pure functions returning new immutable LedgerSnapshot instances
with executable Design-by-Contract invariants (icontract).
"""

from __future__ import annotations

from typing import assert_never

import icontract

from domain_backend_fsm.contracts.order_contract import (
    ALLOWED_TRANSITIONS,
    Cents,
    DuplicateOrderError,
    IdempotencyKey,
    InsufficientFundsError,
    InvalidAmountError,
    InvalidTransitionError,
    LedgerSnapshot,
    OrderId,
    OrderNotFoundError,
    OrderSnapshot,
    OrderStatus,
)


def _with_order(
    ledger: LedgerSnapshot,
    order: OrderSnapshot,
    *,
    buyer_cents: int | None = None,
    escrow_cents: int | None = None,
    merchant_cents: int | None = None,
) -> LedgerSnapshot:
    next_orders = dict(ledger.orders)
    next_orders[order.order_id] = order
    return LedgerSnapshot(
        buyer_cents=ledger.buyer_cents if buyer_cents is None else buyer_cents,
        escrow_cents=ledger.escrow_cents if escrow_cents is None else escrow_cents,
        merchant_cents=ledger.merchant_cents if merchant_cents is None else merchant_cents,
        orders=next_orders,
    )


def _require_order(ledger: LedgerSnapshot, order_id: OrderId) -> OrderSnapshot:
    key = str(order_id)
    if key not in ledger.orders:
        raise OrderNotFoundError(f"Order not found: {key}")
    return ledger.orders[key]


def _validate_transition(current: OrderStatus, target: OrderStatus) -> None:
    if target not in ALLOWED_TRANSITIONS[current]:
        raise InvalidTransitionError(f"Illegal transition: {current.value} -> {target.value}")


def _is_terminal(status: OrderStatus) -> bool:
    match status:
        case OrderStatus.CREATED | OrderStatus.PAID | OrderStatus.SHIPPED:
            return False
        case OrderStatus.COMPLETED | OrderStatus.CANCELLED | OrderStatus.REFUNDED:
            return True
        case _ as unreachable:
            assert_never(unreachable)


def _funds_conserved(ledger: LedgerSnapshot, result: LedgerSnapshot) -> bool:
    return result.total_cents() == ledger.total_cents()


class OrderEscrowEngine:
    """Pure, immutable FSM engine satisfying OrderFsmEngineProtocol."""

    @icontract.ensure(_funds_conserved, "Total funds must be strictly conserved.")
    def create_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        amount_cents: Cents,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        oid = str(order_id)
        key = str(idem_key)
        amt = int(amount_cents)
        if amt <= 0:
            raise InvalidAmountError(f"Order amount must be > 0, got {amt}")

        existing = ledger.orders.get(oid)
        if existing is not None:
            if key in existing.applied_keys:
                return ledger
            raise DuplicateOrderError(f"Order already exists: {oid}")

        order = OrderSnapshot(
            order_id=oid,
            amount_cents=amt,
            status=OrderStatus.CREATED,
            applied_keys=(key,),
        )
        return _with_order(ledger, order)

    @icontract.ensure(_funds_conserved, "Total funds must be strictly conserved.")
    def pay_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        order = _require_order(ledger, order_id)
        key = str(idem_key)
        if key in order.applied_keys:
            return ledger
        _validate_transition(order.status, OrderStatus.PAID)
        if ledger.buyer_cents < order.amount_cents:
            raise InsufficientFundsError(
                f"Buyer balance {ledger.buyer_cents} < order amount {order.amount_cents}"
            )
        updated = OrderSnapshot(
            order_id=order.order_id,
            amount_cents=order.amount_cents,
            status=OrderStatus.PAID,
            applied_keys=(*order.applied_keys, key),
        )
        return _with_order(
            ledger,
            updated,
            buyer_cents=ledger.buyer_cents - order.amount_cents,
            escrow_cents=ledger.escrow_cents + order.amount_cents,
        )

    @icontract.ensure(_funds_conserved, "Total funds must be strictly conserved.")
    def ship_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        order = _require_order(ledger, order_id)
        key = str(idem_key)
        if key in order.applied_keys:
            return ledger
        _validate_transition(order.status, OrderStatus.SHIPPED)
        updated = OrderSnapshot(
            order_id=order.order_id,
            amount_cents=order.amount_cents,
            status=OrderStatus.SHIPPED,
            applied_keys=(*order.applied_keys, key),
        )
        return _with_order(ledger, updated)

    @icontract.ensure(_funds_conserved, "Total funds must be strictly conserved.")
    def complete_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        order = _require_order(ledger, order_id)
        key = str(idem_key)
        if key in order.applied_keys:
            return ledger
        _validate_transition(order.status, OrderStatus.COMPLETED)
        updated = OrderSnapshot(
            order_id=order.order_id,
            amount_cents=order.amount_cents,
            status=OrderStatus.COMPLETED,
            applied_keys=(*order.applied_keys, key),
        )
        return _with_order(
            ledger,
            updated,
            escrow_cents=ledger.escrow_cents - order.amount_cents,
            merchant_cents=ledger.merchant_cents + order.amount_cents,
        )

    @icontract.ensure(_funds_conserved, "Total funds must be strictly conserved.")
    def cancel_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        order = _require_order(ledger, order_id)
        key = str(idem_key)
        if key in order.applied_keys:
            return ledger
        _validate_transition(order.status, OrderStatus.CANCELLED)
        updated = OrderSnapshot(
            order_id=order.order_id,
            amount_cents=order.amount_cents,
            status=OrderStatus.CANCELLED,
            applied_keys=(*order.applied_keys, key),
        )
        return _with_order(ledger, updated)

    @icontract.ensure(_funds_conserved, "Total funds must be strictly conserved.")
    def refund_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        order = _require_order(ledger, order_id)
        key = str(idem_key)
        if key in order.applied_keys:
            return ledger
        _validate_transition(order.status, OrderStatus.REFUNDED)
        updated = OrderSnapshot(
            order_id=order.order_id,
            amount_cents=order.amount_cents,
            status=OrderStatus.REFUNDED,
            applied_keys=(*order.applied_keys, key),
        )
        return _with_order(
            ledger,
            updated,
            escrow_cents=ledger.escrow_cents - order.amount_cents,
            buyer_cents=ledger.buyer_cents + order.amount_cents,
        )

    def is_terminal_order(self, ledger: LedgerSnapshot, order_id: OrderId) -> bool:
        return _is_terminal(_require_order(ledger, order_id).status)

"""Thin Imperative Shell wrapping the verified pure OrderEscrowEngine."""

from __future__ import annotations

from domain_backend_fsm.contracts.order_contract import (
    Cents,
    IdempotencyKey,
    LedgerSnapshot,
    OrderFsmEngineProtocol,
    OrderId,
)
from domain_backend_fsm.src.core.order_engine import OrderEscrowEngine


class OrderEscrowService:
    """Stateful shell delegating all business rules to the pure core."""

    def __init__(
        self,
        initial_buyer_cents: int,
        engine: OrderFsmEngineProtocol | None = None,
    ) -> None:
        self._engine: OrderFsmEngineProtocol = engine if engine is not None else OrderEscrowEngine()
        self._state = LedgerSnapshot(
            buyer_cents=initial_buyer_cents,
            escrow_cents=0,
            merchant_cents=0,
        )

    @property
    def snapshot(self) -> LedgerSnapshot:
        return self._state

    def create(
        self,
        order_id: OrderId,
        amount_cents: Cents,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        self._state = self._engine.create_order(self._state, order_id, amount_cents, idem_key)
        return self._state

    def pay(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        self._state = self._engine.pay_order(self._state, order_id, idem_key)
        return self._state

    def ship(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        self._state = self._engine.ship_order(self._state, order_id, idem_key)
        return self._state

    def complete(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        self._state = self._engine.complete_order(self._state, order_id, idem_key)
        return self._state

    def cancel(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        self._state = self._engine.cancel_order(self._state, order_id, idem_key)
        return self._state

    def refund(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        self._state = self._engine.refund_order(self._state, order_id, idem_key)
        return self._state

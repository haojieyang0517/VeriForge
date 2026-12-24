"""Deterministic Verifier for Domain 1: Hypothesis RuleBasedStateMachine Oracle.

TRUSTED ZONE (Read-Only for AI).
Maintains a tiny, obviously-correct in-memory Reference Oracle and bombards
OrderEscrowEngine with arbitrary sequences of transitions, duplicate replays,
and illegal actions, verifying:
1. Reference-model equivalence on every step.
2. Strict conservation of funds (buyer + escrow + merchant == INITIAL_FUNDS).
3. Non-negative balances and exact escrow accounting.
4. Explicit exception discipline (only declared DomainError subclasses allowed).
5. Idempotent replay invariance.
"""

from __future__ import annotations

import pytest
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import Bundle, RuleBasedStateMachine, invariant, rule

from domain_backend_fsm.contracts.order_contract import (
    Cents,
    DuplicateOrderError,
    IdempotencyKey,
    InsufficientFundsError,
    InvalidAmountError,
    InvalidTransitionError,
    LedgerSnapshot,
    OrderId,
    OrderNotFoundError,
    OrderStatus,
)
from domain_backend_fsm.src.core.order_engine import OrderEscrowEngine

INITIAL_FUNDS = 10_000


class OrderEscrowStateMachine(RuleBasedStateMachine):
    order_ids = Bundle("order_ids")

    def __init__(self) -> None:
        super().__init__()
        self.engine = OrderEscrowEngine()
        self.ledger = LedgerSnapshot(buyer_cents=INITIAL_FUNDS, escrow_cents=0, merchant_cents=0)
        # Tiny Reference Oracle
        self.ref_buyer = INITIAL_FUNDS
        self.ref_escrow = 0
        self.ref_merchant = 0
        self.ref_orders: dict[str, tuple[int, OrderStatus, set[str]]] = {}
        self._seq = 0

    def _next_key(self, prefix: str) -> IdempotencyKey:
        self._seq += 1
        return IdempotencyKey(f"{prefix}-{self._seq}")

    @rule(
        target=order_ids,
        oid=st.sampled_from(["ord-1", "ord-2", "ord-3", "ord-4", "ord-5"]),
        amount=st.integers(min_value=1, max_value=6_000),
    )
    def create_order(self, oid: str, amount: int) -> str:
        key = self._next_key("create")
        if oid in self.ref_orders:
            with pytest.raises(DuplicateOrderError):
                self.engine.create_order(self.ledger, OrderId(oid), Cents(amount), key)
        else:
            self.ledger = self.engine.create_order(self.ledger, OrderId(oid), Cents(amount), key)
            self.ref_orders[oid] = (amount, OrderStatus.CREATED, {str(key)})
            # Idempotent replay must be a pure no-op
            replayed = self.engine.create_order(self.ledger, OrderId(oid), Cents(amount), key)
            assert replayed == self.ledger
        return oid

    @rule(oid=order_ids)
    def pay_order(self, oid: str) -> None:
        amount, status, keys = self.ref_orders[oid]
        key = self._next_key("pay")
        if status != OrderStatus.CREATED:
            with pytest.raises(InvalidTransitionError):
                self.engine.pay_order(self.ledger, OrderId(oid), key)
            return
        if self.ref_buyer < amount:
            with pytest.raises(InsufficientFundsError):
                self.engine.pay_order(self.ledger, OrderId(oid), key)
            return
        self.ledger = self.engine.pay_order(self.ledger, OrderId(oid), key)
        self.ref_buyer -= amount
        self.ref_escrow += amount
        keys.add(str(key))
        self.ref_orders[oid] = (amount, OrderStatus.PAID, keys)
        # Idempotent replay
        assert self.engine.pay_order(self.ledger, OrderId(oid), key) == self.ledger

    @rule(oid=order_ids)
    def ship_order(self, oid: str) -> None:
        amount, status, keys = self.ref_orders[oid]
        key = self._next_key("ship")
        if status != OrderStatus.PAID:
            with pytest.raises(InvalidTransitionError):
                self.engine.ship_order(self.ledger, OrderId(oid), key)
            return
        self.ledger = self.engine.ship_order(self.ledger, OrderId(oid), key)
        keys.add(str(key))
        self.ref_orders[oid] = (amount, OrderStatus.SHIPPED, keys)
        assert self.engine.ship_order(self.ledger, OrderId(oid), key) == self.ledger

    @rule(oid=order_ids)
    def complete_order(self, oid: str) -> None:
        amount, status, keys = self.ref_orders[oid]
        key = self._next_key("complete")
        if status != OrderStatus.SHIPPED:
            with pytest.raises(InvalidTransitionError):
                self.engine.complete_order(self.ledger, OrderId(oid), key)
            return
        self.ledger = self.engine.complete_order(self.ledger, OrderId(oid), key)
        self.ref_escrow -= amount
        self.ref_merchant += amount
        keys.add(str(key))
        self.ref_orders[oid] = (amount, OrderStatus.COMPLETED, keys)
        assert self.engine.complete_order(self.ledger, OrderId(oid), key) == self.ledger

    @rule(oid=order_ids)
    def cancel_order(self, oid: str) -> None:
        amount, status, keys = self.ref_orders[oid]
        key = self._next_key("cancel")
        if status != OrderStatus.CREATED:
            with pytest.raises(InvalidTransitionError):
                self.engine.cancel_order(self.ledger, OrderId(oid), key)
            return
        self.ledger = self.engine.cancel_order(self.ledger, OrderId(oid), key)
        keys.add(str(key))
        self.ref_orders[oid] = (amount, OrderStatus.CANCELLED, keys)
        assert self.engine.cancel_order(self.ledger, OrderId(oid), key) == self.ledger

    @rule(oid=order_ids)
    def refund_order(self, oid: str) -> None:
        amount, status, keys = self.ref_orders[oid]
        key = self._next_key("refund")
        if status not in {OrderStatus.PAID, OrderStatus.SHIPPED}:
            with pytest.raises(InvalidTransitionError):
                self.engine.refund_order(self.ledger, OrderId(oid), key)
            return
        self.ledger = self.engine.refund_order(self.ledger, OrderId(oid), key)
        self.ref_escrow -= amount
        self.ref_buyer += amount
        keys.add(str(key))
        self.ref_orders[oid] = (amount, OrderStatus.REFUNDED, keys)
        assert self.engine.refund_order(self.ledger, OrderId(oid), key) == self.ledger

    @invariant()
    def check_global_invariants(self) -> None:
        assert self.ledger.total_cents() == INITIAL_FUNDS
        assert self.ledger.buyer_cents == self.ref_buyer >= 0
        assert self.ledger.escrow_cents == self.ref_escrow >= 0
        assert self.ledger.merchant_cents == self.ref_merchant >= 0
        # Escrow must equal exact sum of PAID + SHIPPED orders
        expected_escrow = sum(
            amt
            for amt, st_val, _ in self.ref_orders.values()
            if st_val in {OrderStatus.PAID, OrderStatus.SHIPPED}
        )
        assert self.ledger.escrow_cents == expected_escrow
        assert set(self.ledger.orders.keys()) == set(self.ref_orders.keys())
        for oid, (amt, st_val, _) in self.ref_orders.items():
            snap = self.ledger.orders[oid]
            assert snap.amount_cents == amt
            assert snap.status == st_val


TestOrderEscrowFSM = OrderEscrowStateMachine.TestCase
TestOrderEscrowFSM.settings = settings(max_examples=80, stateful_step_count=25, deadline=None)


def test_declared_boundary_errors() -> None:
    engine = OrderEscrowEngine()
    ledger = LedgerSnapshot(buyer_cents=1_000, escrow_cents=0, merchant_cents=0)

    with pytest.raises(InvalidAmountError):
        engine.create_order(ledger, OrderId("bad-1"), Cents(0), IdempotencyKey("k1"))

    with pytest.raises(OrderNotFoundError):
        engine.pay_order(ledger, OrderId("missing"), IdempotencyKey("k2"))

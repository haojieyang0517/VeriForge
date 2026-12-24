"""Async Concurrency Coordinator for Domain 1 (Single-Lock Deadlock-Free Shell).

UNTRUSTED ZONE (AI-editable under strict Vericoding gates).
Wraps the pure OrderEscrowEngine with an asyncio.Lock to guarantee serializable
concurrent execution without data races or lock-order deadlocks.
"""

from __future__ import annotations

import asyncio

from domain_backend_fsm.contracts.order_contract import (
    Cents,
    IdempotencyKey,
    LedgerSnapshot,
    OrderFsmEngineProtocol,
    OrderId,
)
from domain_backend_fsm.src.core.order_engine import OrderEscrowEngine


class AsyncOrderEscrowCoordinator:
    """Deadlock-free asyncio coordinator delegating transitions to the pure FSM core."""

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
        self._lock = asyncio.Lock()

    @property
    def snapshot(self) -> LedgerSnapshot:
        return self._state

    async def create(
        self,
        order_id: OrderId,
        amount_cents: Cents,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot:
        async with self._lock:
            await asyncio.sleep(0)
            self._state = self._engine.create_order(self._state, order_id, amount_cents, idem_key)
            return self._state

    async def pay(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        async with self._lock:
            await asyncio.sleep(0)
            self._state = self._engine.pay_order(self._state, order_id, idem_key)
            return self._state

    async def ship(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        async with self._lock:
            await asyncio.sleep(0)
            self._state = self._engine.ship_order(self._state, order_id, idem_key)
            return self._state

    async def complete(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        async with self._lock:
            await asyncio.sleep(0)
            self._state = self._engine.complete_order(self._state, order_id, idem_key)
            return self._state

    async def refund(self, order_id: OrderId, idem_key: IdempotencyKey) -> LedgerSnapshot:
        async with self._lock:
            await asyncio.sleep(0)
            self._state = self._engine.refund_order(self._state, order_id, idem_key)
            return self._state

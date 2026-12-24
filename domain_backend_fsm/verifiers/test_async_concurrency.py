"""Async Concurrency & Idempotency Race-Freedom Verifier for Domain 1.

TRUSTED ZONE (Read-Only for AI).
Bombards AsyncOrderEscrowCoordinator with concurrent coroutines replaying identical
idempotency keys and competing for limited buyer funds, verifying:
1. Strict fund conservation under concurrency.
2. No double-debit when 20 concurrent payment retries share an idempotency key.
3. Exactly one winner when multiple orders compete for scarce funds.
"""

from __future__ import annotations

import asyncio

import pytest

from domain_backend_fsm.contracts.order_contract import (
    Cents,
    IdempotencyKey,
    InsufficientFundsError,
    OrderId,
    OrderStatus,
)
from domain_backend_fsm.src.shell.async_coordinator import AsyncOrderEscrowCoordinator


@pytest.mark.asyncio
async def test_concurrent_idempotent_payment_no_double_debit() -> None:
    initial = 5_000
    coord = AsyncOrderEscrowCoordinator(initial_buyer_cents=initial)
    oid = OrderId("ord-concurrent-1")
    await coord.create(oid, Cents(1_500), IdempotencyKey("create-1"))

    # Fire 20 concurrent payment retries with the exact same idempotency key
    same_key = IdempotencyKey("pay-retry-same")
    await asyncio.gather(*(coord.pay(oid, same_key) for _ in range(20)))

    snap = coord.snapshot
    assert snap.total_cents() == initial
    assert snap.buyer_cents == 3_500
    assert snap.escrow_cents == 1_500
    assert snap.merchant_cents == 0
    assert snap.orders[str(oid)].status == OrderStatus.PAID


@pytest.mark.asyncio
async def test_concurrent_scarce_funds_serializability() -> None:
    initial = 1_000
    coord = AsyncOrderEscrowCoordinator(initial_buyer_cents=initial)
    order_ids = [OrderId(f"race-{i}") for i in range(10)]
    for i, oid in enumerate(order_ids):
        await coord.create(oid, Cents(600), IdempotencyKey(f"c-{i}"))

    async def _try_pay(idx: int, oid: OrderId) -> bool:
        try:
            await coord.pay(oid, IdempotencyKey(f"p-{idx}"))
            return True
        except InsufficientFundsError:
            return False

    outcomes = await asyncio.gather(*(_try_pay(i, oid) for i, oid in enumerate(order_ids)))
    # Buyer has 1000 cents, each order costs 600 -> strictly 1 order may succeed
    assert sum(1 for ok in outcomes if ok) == 1
    snap = coord.snapshot
    assert snap.total_cents() == initial
    assert snap.buyer_cents == 400
    assert snap.escrow_cents == 600

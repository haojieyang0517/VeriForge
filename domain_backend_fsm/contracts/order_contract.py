"""Immutable Contracts for Domain 1: Order Escrow Finite State Machine.

TRUSTED ZONE (Read-Only for AI).
Defines:
- Branded domain types (NewType) to prevent primitive obsession.
- Exhaustive OrderStatus StrEnum.
- Explicit declared exception hierarchy (inspired by Nagini's Exsures).
- Strict, frozen Pydantic v2 snapshots forbidding extra fields and coercion.
- Structural Protocol for the pure FSM engine.
"""

from __future__ import annotations

from enum import StrEnum
from typing import NewType, Protocol

from pydantic import BaseModel, ConfigDict, Field

OrderId = NewType("OrderId", str)
IdempotencyKey = NewType("IdempotencyKey", str)
Cents = NewType("Cents", int)


class OrderStatus(StrEnum):
    CREATED = "CREATED"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"


# Explicit declared domain exceptions (Nagini Exsures principle: no undeclared errors)
class DomainError(Exception):
    """Base class for all declared FSM domain exceptions."""


class DuplicateOrderError(DomainError):
    """Raised when creating an order with an already existing OrderId."""


class OrderNotFoundError(DomainError):
    """Raised when referencing a non-existent OrderId."""


class InvalidTransitionError(DomainError):
    """Raised when an action violates the FSM transition table."""


class InsufficientFundsError(DomainError):
    """Raised when buyer balance cannot cover order payment."""


class InvalidAmountError(DomainError):
    """Raised when an order amount is not strictly positive."""


ALLOWED_TRANSITIONS: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.CREATED: frozenset({OrderStatus.PAID, OrderStatus.CANCELLED}),
    OrderStatus.PAID: frozenset({OrderStatus.SHIPPED, OrderStatus.REFUNDED}),
    OrderStatus.SHIPPED: frozenset({OrderStatus.COMPLETED, OrderStatus.REFUNDED}),
    OrderStatus.COMPLETED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
    OrderStatus.REFUNDED: frozenset(),
}


class OrderSnapshot(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    order_id: str = Field(min_length=1)
    amount_cents: int = Field(gt=0)
    status: OrderStatus
    applied_keys: tuple[str, ...] = ()


class LedgerSnapshot(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    buyer_cents: int = Field(ge=0)
    escrow_cents: int = Field(ge=0)
    merchant_cents: int = Field(ge=0)
    orders: dict[str, OrderSnapshot] = Field(default_factory=dict)

    def total_cents(self) -> int:
        return self.buyer_cents + self.escrow_cents + self.merchant_cents


class OrderFsmEngineProtocol(Protocol):
    def create_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        amount_cents: Cents,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot: ...

    def pay_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot: ...

    def ship_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot: ...

    def complete_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot: ...

    def cancel_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot: ...

    def refund_order(
        self,
        ledger: LedgerSnapshot,
        order_id: OrderId,
        idem_key: IdempotencyKey,
    ) -> LedgerSnapshot: ...

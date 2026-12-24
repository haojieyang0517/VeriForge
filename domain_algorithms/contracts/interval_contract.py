"""Immutable Contracts for Domain 3: Weighted Interval Scheduling.

TRUSTED ZONE (Read-Only for AI).
Defines frozen value types, explicit exception contracts, and pure verification
predicates shared between contracts and verifiers.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


class AlgorithmContractError(Exception):
    """Base class for all declared algorithm domain exceptions."""


class InvalidIntervalError(AlgorithmContractError):
    """Raised when an interval has start >= end, negative weight, or duplicate id."""


@dataclass(frozen=True)
class IntervalJob:
    job_id: str
    start: int
    end: int
    weight: int


@dataclass(frozen=True)
class ScheduleResult:
    selected: tuple[IntervalJob, ...]
    total_weight: int


def validate_jobs_input(jobs: Sequence[IntervalJob]) -> None:
    seen_ids: set[str] = set()
    for job in jobs:
        if not job.job_id:
            raise InvalidIntervalError("job_id must be non-empty.")
        if job.job_id in seen_ids:
            raise InvalidIntervalError(f"Duplicate job_id: {job.job_id}")
        if job.start >= job.end:
            raise InvalidIntervalError(
                f"Interval '{job.job_id}' must satisfy start < end, got [{job.start}, {job.end})."
            )
        if job.weight < 0:
            raise InvalidIntervalError(
                f"Interval '{job.job_id}' weight must be >= 0, got {job.weight}."
            )
        seen_ids.add(job.job_id)


def is_valid_non_overlapping_schedule(selected: Sequence[IntervalJob]) -> bool:
    """Return True iff selected intervals are pairwise non-overlapping (end_i <= start_j)."""
    if len(selected) <= 1:
        return True
    ordered = sorted(selected, key=lambda j: (j.start, j.end))
    return all(ordered[i].end <= ordered[i + 1].start for i in range(len(ordered) - 1))

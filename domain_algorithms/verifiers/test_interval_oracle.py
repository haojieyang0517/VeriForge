"""Deterministic Verifier for Domain 3: Brute-Force Oracle, Metamorphic & Complexity Gates.

TRUSTED ZONE (Read-Only for AI).
Verifies:
1. Differential Testing (Oracle): compares O(N log N) DP against a tiny,
   obviously-correct O(2^N) brute-force enumerator over arbitrary random inputs.
2. Metamorphic Relations:
   - Positive weight scaling by k scales optimal total_weight by exact factor k.
   - Global time translation by delta leaves optimal total_weight invariant.
   - Input permutation leaves optimal total_weight invariant.
3. Complexity & Memory Regression Gate: enforces fast execution and bounded
   memory on N=2000 adversarial inputs (blocking hidden O(N^2) / O(2^N) regressions).
"""

from __future__ import annotations

import time
import tracemalloc
from collections.abc import Sequence

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from domain_algorithms.contracts.interval_contract import (
    IntervalJob,
    InvalidIntervalError,
    is_valid_non_overlapping_schedule,
)
from domain_algorithms.src.core.weighted_interval import solve_weighted_interval_scheduling


def _brute_force_oracle_max_weight(jobs: Sequence[IntervalJob]) -> int:
    """Obviously-correct O(2^N) brute-force reference oracle for small N."""
    ordered = sorted(jobs, key=lambda j: (j.start, j.end))
    n = len(ordered)
    best = 0
    for mask in range(1 << n):
        chosen: list[IntervalJob] = []
        total = 0
        for i in range(n):
            if mask & (1 << i):
                chosen.append(ordered[i])
                total += ordered[i].weight
        if total > best and is_valid_non_overlapping_schedule(chosen):
            best = total
    return best


@st.composite
def interval_job_lists(
    draw: st.DrawFn,
    min_size: int = 0,
    max_size: int = 11,
) -> list[IntervalJob]:
    n = draw(st.integers(min_value=min_size, max_value=max_size))
    jobs: list[IntervalJob] = []
    for idx in range(n):
        start = draw(st.integers(min_value=-20, max_value=20))
        duration = draw(st.integers(min_value=1, max_value=15))
        weight = draw(st.integers(min_value=0, max_value=100))
        jobs.append(
            IntervalJob(job_id=f"j-{idx}", start=start, end=start + duration, weight=weight)
        )
    return jobs


@settings(max_examples=120, deadline=None)
@given(jobs=interval_job_lists(min_size=0, max_size=11))
def test_differential_against_bruteforce_oracle(jobs: list[IntervalJob]) -> None:
    """O(N log N) solution must match O(2^N) brute-force oracle on every input."""
    res = solve_weighted_interval_scheduling(jobs)
    expected_opt = _brute_force_oracle_max_weight(jobs)

    assert res.total_weight == expected_opt
    assert sum(j.weight for j in res.selected) == expected_opt
    assert is_valid_non_overlapping_schedule(res.selected)
    # Selected must be a subset of input jobs with no duplicates
    input_set = set(jobs)
    assert len(res.selected) == len(set(res.selected))
    assert set(res.selected).issubset(input_set)


@settings(max_examples=80, deadline=None)
@given(
    jobs=interval_job_lists(min_size=1, max_size=25),
    scale=st.integers(min_value=1, max_value=50),
    shift=st.integers(min_value=-10_000, max_value=10_000),
    perm_data=st.data(),
)
def test_metamorphic_invariants(
    jobs: list[IntervalJob],
    scale: int,
    shift: int,
    perm_data: st.DataObject,
) -> None:
    """Verify weight-scaling, time-translation, and permutation metamorphic laws."""
    base = solve_weighted_interval_scheduling(jobs)

    scaled_jobs = [
        IntervalJob(job_id=j.job_id, start=j.start, end=j.end, weight=j.weight * scale)
        for j in jobs
    ]
    assert solve_weighted_interval_scheduling(scaled_jobs).total_weight == base.total_weight * scale

    shifted_jobs = [
        IntervalJob(job_id=j.job_id, start=j.start + shift, end=j.end + shift, weight=j.weight)
        for j in jobs
    ]
    assert solve_weighted_interval_scheduling(shifted_jobs).total_weight == base.total_weight

    shuffled_jobs = perm_data.draw(st.permutations(jobs))
    assert solve_weighted_interval_scheduling(shuffled_jobs).total_weight == base.total_weight


def test_complexity_and_memory_gate() -> None:
    """Adversarial N=2000 input must finish quickly with bounded peak memory."""
    n = 2_000
    jobs = [
        IntervalJob(
            job_id=f"adv-{i}",
            start=i % 50,
            end=(i % 50) + (i % 17) + 1,
            weight=(i * 37) % 1000 + 1,
        )
        for i in range(n)
    ]
    tracemalloc.start()
    t0 = time.perf_counter()
    res = solve_weighted_interval_scheduling(jobs)
    elapsed_sec = time.perf_counter() - t0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert is_valid_non_overlapping_schedule(res.selected)
    assert res.total_weight == sum(j.weight for j in res.selected)
    assert elapsed_sec < 1.0, f"Complexity regression suspected: took {elapsed_sec:.3f}s"
    assert peak_bytes < 10 * 1024 * 1024, f"Memory regression suspected: {peak_bytes} bytes"


def test_declared_input_validation_errors() -> None:
    with pytest.raises(InvalidIntervalError):
        solve_weighted_interval_scheduling([IntervalJob("bad-1", start=5, end=5, weight=10)])
    with pytest.raises(InvalidIntervalError):
        solve_weighted_interval_scheduling([IntervalJob("bad-2", start=0, end=5, weight=-1)])
    with pytest.raises(InvalidIntervalError):
        solve_weighted_interval_scheduling(
            [
                IntervalJob("dup", start=0, end=2, weight=5),
                IntervalJob("dup", start=2, end=4, weight=5),
            ]
        )

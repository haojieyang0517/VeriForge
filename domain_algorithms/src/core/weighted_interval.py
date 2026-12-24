"""O(N log N) Weighted Interval Scheduling via Dynamic Programming + Binary Search.

UNTRUSTED ZONE (AI-editable under strict Vericoding gates).
"""

from __future__ import annotations

from collections.abc import Sequence

import icontract

from domain_algorithms.contracts.interval_contract import (
    IntervalJob,
    ScheduleResult,
    is_valid_non_overlapping_schedule,
    validate_jobs_input,
)


def _is_non_decreasing(ends: list[int]) -> bool:
    return all(ends[i] <= ends[i + 1] for i in range(len(ends) - 1))


def _hi_in_bounds(ends: list[int], hi: int) -> bool:
    return 0 <= hi <= len(ends)


def _result_in_bounds(hi: int, result: int) -> bool:
    return -1 <= result < hi


def _result_valid_end(ends: list[int], target_start: int, result: int) -> bool:
    return result == -1 or ends[result] <= target_start


def _result_is_rightmost(ends: list[int], target_start: int, hi: int, result: int) -> bool:
    return result + 1 >= hi or ends[result + 1] > target_start


def _weight_sum_matches(result: ScheduleResult) -> bool:
    return result.total_weight == sum(j.weight for j in result.selected)


def _schedule_non_overlapping(result: ScheduleResult) -> bool:
    return is_valid_non_overlapping_schedule(result.selected)


def _binary_search_latest(ends: list[int], target_start: int, hi: int) -> int:
    """Internal O(log N) binary search assuming caller already sorted `ends`."""
    lo = 0
    right = hi - 1
    ans = -1
    while lo <= right:
        mid = (lo + right) // 2
        if ends[mid] <= target_start:
            ans = mid
            lo = mid + 1
        else:
            right = mid - 1
    return ans


@icontract.require(_is_non_decreasing, "ends must be sorted in non-decreasing order.")
@icontract.require(_hi_in_bounds, "hi must be within [0, len(ends)].")
@icontract.ensure(_result_in_bounds, "result index must lie in [-1, hi).")
@icontract.ensure(_result_valid_end, "if found, ends[result] must be <= target_start.")
@icontract.ensure(
    _result_is_rightmost,
    "result must be the rightmost index satisfying ends[idx] <= target_start.",
)
def find_latest_non_overlapping(ends: list[int], target_start: int, hi: int) -> int:
    """Binary search for rightmost index in [0, hi) with ends[idx] <= target_start."""
    return _binary_search_latest(ends, target_start, hi)


@icontract.ensure(_weight_sum_matches, "total_weight must equal sum of selected job weights.")
@icontract.ensure(
    _schedule_non_overlapping,
    "selected schedule must be strictly non-overlapping.",
)
def solve_weighted_interval_scheduling(jobs: Sequence[IntervalJob]) -> ScheduleResult:
    """Compute an optimal non-overlapping subset maximizing total weight in O(N log N)."""
    validate_jobs_input(jobs)
    n = len(jobs)
    if n == 0:
        return ScheduleResult(selected=(), total_weight=0)

    ordered = sorted(jobs, key=lambda j: (j.end, j.start, j.job_id))
    ends = [job.end for job in ordered]

    prev_idx = [_binary_search_latest(ends, ordered[i].start, i) for i in range(n)]

    # dp[i + 1] = max total weight using subset of ordered[0..i]
    dp = [0] * (n + 1)
    take = [False] * n

    for i in range(n):
        include_weight = ordered[i].weight + dp[prev_idx[i] + 1]
        exclude_weight = dp[i]
        if include_weight > exclude_weight:
            dp[i + 1] = include_weight
            take[i] = True
        else:
            dp[i + 1] = exclude_weight
            take[i] = False

    # Backtrack optimal subset
    chosen: list[IntervalJob] = []
    idx = n - 1
    while idx >= 0:
        if take[idx]:
            chosen.append(ordered[idx])
            idx = prev_idx[idx]
        else:
            idx -= 1

    chosen.reverse()
    return ScheduleResult(selected=tuple(chosen), total_weight=dp[n])

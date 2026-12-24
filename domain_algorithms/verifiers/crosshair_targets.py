"""L4 Formal / Symbolic Execution Target for CrossHair (Z3 SMT Solver).

TRUSTED ZONE (Read-Only for AI).
CrossHair executes this module symbolically via Z3 SMT to mathematically search
for counterexamples violating binary-search preconditions/postconditions over
arbitrary integer inputs.
"""

from __future__ import annotations

import icontract

from domain_algorithms.src.core.weighted_interval import find_latest_non_overlapping


def _sorted_3(a: int, b: int, c: int) -> bool:
    return a <= b <= c


def _exact_partition_3(a: int, b: int, c: int, target: int, result: int) -> bool:
    return (
        (result == -1 and target < a)
        or (result == 0 and a <= target < b)
        or (result == 1 and b <= target < c)
        or (result == 2 and c <= target)
    )


def _exact_single(x: int, target: int, result: int) -> bool:
    return result == 0 if x <= target else result == -1


@icontract.require(_sorted_3)
@icontract.ensure(
    _exact_partition_3,
    "Binary search must exactly partition sorted 3-element array.",
)
def verify_binary_search_exact_partition_3(a: int, b: int, c: int, target: int) -> int:
    return find_latest_non_overlapping([a, b, c], target, 3)


@icontract.ensure(
    _exact_single,
    "Single-element binary search boundary must be exact.",
)
def verify_binary_search_single(x: int, target: int) -> int:
    return find_latest_non_overlapping([x], target, 1)

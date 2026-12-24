/-
  L5 Unbounded Deductive Proof Slot (Lean 4 Specification Bridge)
  Inspired by VeriBench (2025-2026) & FVSpec: bridges Python/Hypothesis/icontract
  properties of `find_latest_non_overlapping` into Lean 4 theorem proving.
-/

def IsNonDecreasing (ends : Array Int) : Prop :=
  ∀ i j : Nat, (hi : i < j) → (hj : j < ends.size) →
    ends[i]'(Nat.lt_trans hi hj) ≤ ends[j]'hj

def LatestNonOverlappingSpec
    (ends : Array Int) (targetStart : Int) (hi : Nat) (res : Int) : Prop :=
  (-1 ≤ res ∧ res < (hi : Int)) ∧
  (res = -1 ∨ ∃ idx : Nat, (idx : Int) = res ∧ ∃ h : idx < ends.size, ends[idx]'h ≤ targetStart) ∧
  (res + 1 ≥ (hi : Int) ∨
    ∃ nextIdx : Nat, (nextIdx : Int) = res + 1 ∧ ∃ h : nextIdx < ends.size, ends[nextIdx]'h > targetStart)

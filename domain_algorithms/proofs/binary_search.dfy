// L5 Unbounded Deductive Proof Slot (Dafny)
// Companion to domain_algorithms/src/core/weighted_interval.py::find_latest_non_overlapping
// Compatible with VeriGate's Dafny backend (`python -m verigate prove --backend dafny`).

method FindLatestNonOverlapping(ends: seq<int>, targetStart: int, hi: int) returns (ans: int)
  requires 0 <= hi <= |ends|
  requires forall i, j :: 0 <= i < j < |ends| ==> ends[i] <= ends[j]
  ensures -1 <= ans < hi
  ensures ans == -1 || ends[ans] <= targetStart
  ensures ans + 1 >= hi || ends[ans + 1] > targetStart
{
  var lo := 0;
  var right := hi - 1;
  ans := -1;

  while lo <= right
    invariant 0 <= lo <= hi
    invariant -1 <= right < hi
    invariant -1 <= ans < lo
    invariant ans == -1 || ends[ans] <= targetStart
    invariant forall k :: 0 <= k <= ans ==> ends[k] <= targetStart
    invariant forall k :: right < k < hi ==> ends[k] > targetStart
    decreases right - lo + 1
  {
    var mid := (lo + right) / 2;
    if ends[mid] <= targetStart {
      ans := mid;
      lo := mid + 1;
    } else {
      right := mid - 1;
    }
  }
}

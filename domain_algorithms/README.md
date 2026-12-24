# 域 3：核心算法（Weighted Interval Scheduling）

## 1. 校验锚点设计
- **暴力穷举差分对拍（Differential Testing / Oracle）**：
  - 可信区内置极简 15 行 $O(2^N)$ 暴力穷举参考解 `_brute_force_max_weight`，由 `Hypothesis` 生成随机区间集（含端点相接 `end == start`、零权重、未排序、全重叠、空集）与 $O(N \log N)$ DP 实现逐一对拍，证明全局最优性。
- **变质测试（Metamorphic Testing）**：
  - 权重正整数倍缩放 $k$ 倍 → 最优总权精确变为 $k \times W^*$；
  - 时间轴整体平移 $\Delta$ → 最优总权严格不变；
  - 输入顺序随机置换 → 最优总权严格不变。
- **确定性复杂度与内存门禁**：
  - 构造 $N = 2000$ 对抗区间输入，断言执行耗时 `< 1.0s` 且峰值内存 `< 10MB`，防止 AI 悄悄把 $O(N \log N)$ 退化成 $O(N^2)$。
- **L4 符号执行（`CrossHair` + Z3 SMT）**：
  - 对核心二分查找函数 `find_latest_non_overlapping` 挂载 `icontract` 前置/后置条件，并在 `verifiers/crosshair_targets.py` 中用 Z3 SMT 求解器在全整数空间数学验证边界无反例。
- **架构拓扑守护**：`import-linter` 锁死 `contracts` 与 `src/core` 隔离。

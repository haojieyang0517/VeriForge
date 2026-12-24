# 域 2：数据处理与科学计算（Causal Rolling Feature Pipeline）

## 1. 校验锚点设计
- **表格契约（`Pandera`）**：
  - 入口 `RAW_TIMESERIES_SCHEMA` 严格锁死列名、dtype（`int64`/`float64`）、禁止多余列（`strict=True`）、时间戳严格递增、数值全部有限（零 `NaN`/零 `Inf`）。
  - 出口 `FEATURE_TIMESERIES_SCHEMA` 锁死输出特征列、`rolling_std >= 0`、零 `NaN`/零 `Inf`。
- **张量符号维度契约（`jaxtyping` + `beartype`）**：
  - `FeatureMatrix = Float[np.ndarray, "rows 3"]`，运行期 100% 确定性拦截维度错配和隐式广播。
- **反事实防未来数据泄漏（No Look-Ahead Bias）**：
  - 随机生成时间序列并在任意切分点 $T$ 之后大幅篡改未来数据，断言 $t \le T$ 的所有特征输出**按位完全一致**。
- **数值稳定性与数学不变量**：
  - 全程在 `np.errstate(all="raise")` 下执行，任何除零/溢出立即报错而非静默扩散 `NaN`。
  - 验证正线性仿射变换不变性（$v' = a \cdot v + b, a > 0$ 时 `zscore` 严格不变）、常数序列零除零崩溃、空表/单行边界、输入不可变性。
- **架构拓扑守护**：`import-linter` 锁死 `src/core` 与 `src/shell` 单向隔离。

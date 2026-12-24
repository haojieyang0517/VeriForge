# VeriForge

> **Verifiable-by-Design Python Engineering Blueprint & Deterministic Vericoding CLI.**  
> 从 Vibe Coding 转向 **Vericoding**：AI 在受限沙箱内自由探索实现，最终裁决 100% 交由**锚定、稳定、准确、不可改**的 8 道确定性机器门禁，彻底消除大语言模型的概率性裁判。

[![CI](https://github.com/haojieyang0517/VeriForge/actions/workflows/veriforge.yml/badge.svg)](https://github.com/haojieyang0517/VeriForge/actions/workflows/veriforge.yml)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pyright Strict](https://img.shields.io/badge/Pyright-Strict%200%20Errors%20%2F%200%20Warnings-3178C6)](https://github.com/microsoft/pyright)
[![Astral ty](https://img.shields.io/badge/Type%20Checker-Astral%20ty%20Rust-f97316)](https://github.com/astral-sh/ty)
[![Z3 SMT](https://img.shields.io/badge/SMT-CrossHair%20%2B%20Z3-a855f7)](https://github.com/pschanely/CrossHair)
[![Proof-Carrying](https://img.shields.io/badge/Attestation-in--toto%20v1-22c55e)](https://in-toto.io/)
[![Companion](https://img.shields.io/badge/Companion-VeriGate-38bdf8)](https://github.com/haojieyang0517/VeriGate)

---

## 为什么需要 VeriForge？

在 AI 辅助开发（Vibe Coding）中，代码生成速度远超人类理解与审查速度，常见失控根因包括：
- **上下文漂移与架构腐蚀**：多轮生成后破坏分层边界、引入循环依赖；
- **奖励劫持（Reward Hacking）**：AI 为求测试通过，悄悄修改测试、添加 `# type: ignore` / `# noqa`、使用 `Any` 或吞掉异常；
- **隐藏域级暗坑**：后端并发双扣与资金不守恒、科学计算中的 `NaN` 静默传播 / 浮点灾难性抵消 / 未来数据泄漏（Look-ahead Bias）、算法中的边界 off-by-one 与隐式 $O(N^2)$ 复杂度退化。

**VeriForge** 是一套内生于业务仓库的 **Python Vericoding 脚手架 CLI 与三域示范蓝图**，通过 **OS 级只读沙箱 + SHA-256 信任根 + 双引擎静态强类型 + 领域专属确定性裁判 + 变异测试自检 + Proof-Carrying 凭证**，让业务代码从第一行起就“天生可验证”。

### 与 [VeriGate](https://github.com/haojieyang0517/VeriGate) 的生态关系

| 项目 | 角色定位 | 核心职责 |
| :--- | :--- | :--- |
| **VeriForge**（本项目） | **Forge（锻造底座）** | 规范业务工程内部结构（`Functional Core, Imperative Shell`、`contracts / verifiers / src` 分区、领域契约与参考模型、OS 只读沙箱、Proof-Carrying 凭证） |
| **[VeriGate](https://github.com/haojieyang0517/VeriGate)** | **Gate（通用裁判机）** | 外部只读形式化验证与安全体检平台（Z3/CrossHair、SymPy、mpmath、8 维安全扫描、Dafny/Nagini 证明后端、MCP Server） |

两者构成 **Forge（锻造）→ Gate（把关）** 的完整 Vericoding 闭环。

---

## 理论与前沿基础
1. **CAV 2018《Nagini: A Static Verifier for Python》**（Eilers & Müller, ETH Zurich）：受控静态 Python 子集、显式契约与异常规范（`Requires`/`Ensures`/`Exsures`）、模块化隔离验证。
2. **CEGIS（Counterexample-Guided Inductive Synthesis）**：机器门禁输出结构化反例 JSON（`--cegis-json`）驱动 Coding Agent 定向修复。
3. **Proof-Carrying PR（in-toto Statement v1）**：门禁全绿时签发绑定 `gitCommit` 与 `trustRootSha256` 的不可篡改凭证，由 CI 确定性核验。
4. **VeriBench / FVSpec（2025–2026）**：算法域预留 L5 无界演绎证明槽（Dafny `.dfy` + Lean 4 `.lean` 规约桥接）。

---

## 八道确定性校验门禁（`veriforge verify`）

全流程零 LLM 参与，任一门禁失败立刻短路并输出机器可读的 CEGIS 反例 JSON：

| 门禁 | 校验引擎 | 核心作用 |
| :--- | :--- | :--- |
| **Gate 0** | `_vericoding_core/manifest_guard.py` | **不可改信任根**：校验全部 33 个可信文件的 SHA-256 哈希，阻断任何私改契约/测试行为 |
| **Gate 1** | `_vericoding_core/ast_guard.py` | **AST 受控子集与防作弊**：拦截 `Any`、`cast`、`# type: ignore`、`# noqa`、`eval`/`exec`、反射、警告吞噬、裸 `except`、导入测试库 |
| **Gate 2** | `ruff` | 静态规范、强制类型注解（`ANN`）、安全静态检查（`S`）、禁止盲目捕获异常（`BLE`） |
| **Gate 3** | `pyright --strict` + **Astral `ty`** | **双引擎严格静态类型检查**（全仓 `0 errors, 0 warnings` + 毫秒级 Rust `ty` 交叉验证） |
| **Gate 4** | `import-linter` | 架构拓扑守护：锁死 `src/core` 不得反向导入 `src/shell` 或 `verifiers`，`contracts` 严格独立 |
| **Gate 5** | `pytest` + `Hypothesis` (+ `--holdout-dir`) | 三大业务域性质验证、状态机模型爆破、并发竞态、Pandas vs Polars 对拍、50 位 `mpmath`、SymPy 恒等式、暴力 Oracle 对拍与复杂度门禁 |
| **Gate 6** | `CrossHair` + `Z3 SMT` | （Deep）核心算法二分边界数学符号执行，全整数空间搜索反例 |
| **Gate 7** | `_vericoding_core/mutation_guard.py` | （Deep）**Meta-Verification**：Trivial-Stub 弱规约反证 + 子进程隔离 AST 变异测试（比较/算术变异 + 死循环超时击杀，强制高变异杀死率） |

---

## 三大业务域落地详解

### 1. 后端业务与状态机（`domain_backend_fsm/`）
- **纯内核**：`OrderEscrowEngine`（不可变 `LedgerSnapshot`、`Pydantic v2 strict/frozen`、`NewType`、`StrEnum` + `assert_never`、`icontract` 命名谓词）。
- **并发外壳**：`AsyncOrderEscrowCoordinator`（单锁串行化防死锁与竞态）。
- **确定性裁判**：
  - `Hypothesis RuleBasedStateMachine` 极简内存参考模型全随机序列爆破；
  - `asyncio.gather` 高并发 20 路幂等重试防双扣 + 稀缺资金可串行化竞争压测。

### 2. 数据处理与科学计算（`domain_dataproc_scicomp/`）
- **双引擎纯内核**：Pandas/NumPy 防上溢/下溢 max-abs 缩放 RMS 内核 + 独立 **Polars** 因果滚动特征内核。
- **确定性裁判**：
  - **`Pandera` 强类型 `DataFrameModel`**（`RawTimeseriesModel` / `FeatureTimeseriesModel`）+ **`jaxtyping` + `beartype`** 符号维度锁 `Float[np.ndarray, "rows 3"]`；
  - **反事实防未来数据泄漏（No Look-Ahead Bias）**：篡改切分点 $T$ 之后全部未来数据，断言 $t \le T$ 历史输出按位一致；
  - **Pandas vs Polars 差分对拍** + **50 位十进制 `mpmath` 参照 Oracle**（验证对 `1e7 + small_noise` 灾难性抵消免疫）；
  - 全程 `np.errstate(all="raise")` 运行 + 正线性仿射变换不变性。

### 3. 核心算法（`domain_algorithms/`）
- **纯内核**：$O(N \log N)$ 动态规划 + 二分查找求解加权区间调度（Weighted Interval Scheduling）。
- **确定性裁判**：
  - $O(2^N)$ **暴力穷举差分对拍 Oracle** + 变质测试（缩放/平移/置换不变性）+ $N = 2000$ 耗时与 `tracemalloc` 内存门禁；
  - **SymPy 符号代数恒等式验证**；
  - **CrossHair + Z3 SMT 符号执行** + **Gate 7 AST 变异测试**；
  - **L5 无界演绎证明槽**：`proofs/binary_search.dfy`（Dafny 循环不变量与终止秩函数）与 `proofs/binary_search.lean`（Lean 4 定理规约桥接）。

---

## 快速开始（`veriforge` CLI）

```bash
# 1. 安装运行与确定性校验工具链
uv sync --group verify

# 2. 检查本机确定性验证引擎状态
uv run veriforge doctor

# 3. 运行快速门禁（Gate 0 ~ Gate 5，支持 pyright / ty / both）
uv run veriforge verify --mode fast --type-checker both

# 4. 运行全量深度门禁（Gate 0 ~ Gate 7）并签发 CEGIS 报告与 Proof-Carrying 凭证
uv run veriforge verify \
  --mode deep \
  --type-checker both \
  --cegis-json cegis_report.json \
  --cert proof_certificate.json

# 5. 确定性核验 Proof-Carrying 凭证
uv run veriforge verify-cert proof_certificate.json

# 6. 一键初始化新项目的 VeriForge 工程骨架
uv run veriforge init ./my-new-project --domains backend,dataproc,algo
```

### 人类维护信任根与 OS 级只读沙箱
- 人类修改 `contracts/`、`verifiers/` 或配置后，重新锚定 SHA-256 信任根：
  ```bash
  uv run veriforge lock
  ```
- 给 Coding Agent 提供 **OS 内核级只读挂载沙箱**（`contracts/` 与 `verifiers/` 挂载为 `:ro`，无网络访问，仅 `src/` 可写）：
  ```bash
  docker compose -f sandbox/docker-compose.agent.yml run --rm coding-agent-sandbox
  ```

---

## License

MIT

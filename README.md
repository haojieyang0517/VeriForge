# VeriForge

> **Verifiable-by-Design Python Engineering Blueprint for the Vericoding Era.**  
> 从 Vibe Coding 转向 **Vericoding**：AI 在受限沙箱内自由探索实现，最终裁决 100% 交由**锚定、稳定、准确、不可改**的确定性机器门禁，彻底消除大语言模型的概率性裁判。

[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pyright Strict](https://img.shields.io/badge/Pyright-Strict%200%20Errors-3178C6)](https://github.com/microsoft/pyright)
[![Hypothesis](https://img.shields.io/badge/Oracle-Hypothesis%20PBT-22c55e)](https://hypothesis.readthedocs.io/)
[![Z3 SMT](https://img.shields.io/badge/SMT-CrossHair%20%2B%20Z3-a855f7)](https://github.com/pschanely/CrossHair)
[![Companion](https://img.shields.io/badge/Companion-VeriGate-38bdf8)](https://github.com/haojieyang0517/VeriGate)

---

## 为什么需要 VeriForge？

在 AI 辅助开发（Vibe Coding）中，代码生成速度远超人类的理解与审查速度，常见失控根因包括：
- **上下文漂移与架构腐蚀**：多轮生成后破坏分层边界、引入循环依赖；
- **奖励劫持（Reward Hacking）**：AI 为求测试通过，悄悄修改测试、添加 `# type: ignore` / `# noqa`、使用 `Any` 或吞掉异常；
- **隐藏域级暗坑**：后端非法状态跃迁与资金不守恒、科学计算中的 `NaN` 静默传播与未来数据泄漏（Look-ahead Bias）、算法中的边界 off-by-one 与隐式 $O(N^2)$ 复杂度退化。

**VeriForge** 是一套内生于业务仓库的 **Python Vericoding 工程底座与三域示范蓝图**，通过 **物理信任根隔离 + 受控 Python 静态子集 + 领域专属确定性裁判（Oracle）**，让业务代码从第一行起就“天生可验证”。

### 与 [VeriGate](https://github.com/haojieyang0517/VeriGate) 的生态关系

| 项目 | 角色定位 | 核心职责 |
| :--- | :--- | :--- |
| **VeriForge**（本项目） | **Forge（锻造底座）** | 规范业务工程内部结构（`Functional Core, Imperative Shell`、`contracts / verifiers / src` 分区、领域契约与参考模型），让代码天生可验证 |
| **[VeriGate](https://github.com/haojieyang0517/VeriGate)** | **Gate（通用裁判机）** | 外部只读形式化验证与安全体检平台（Z3/CrossHair、SymPy、mpmath、变异测试、8 维安全扫描、in-toto 存证、MCP Server） |

两者构成 **Forge（锻造）→ Gate（把关）** 的完整 Vericoding 闭环。

---

## 理论基础

本工程的设计吸收了以下经典形式化验证思想：
1. **CAV 2018《Nagini: A Static Verifier for Python》**（Marco Eilers & Peter Müller, ETH Zurich, LNCS 10981, pp. 596–603）：
   - **受控静态 Python 子集**：强制 PEP 484 非渐进静态类型（禁用 `Any`、反射、`eval`/`exec` 等动态逃逸），超出子集直接静态拒绝；
   - **显式契约与异常后置条件（`Requires` / `Ensures` / `Exsures`）**：使用强类型命名谓词 + `icontract` 表达前置/后置不变量，并显式声明受检异常层级；
   - **模块化验证**：通过纯函数核心 + 不可变快照 + 依赖拓扑锁，确保单模块改动不污染其他已验证模块。
2. **CEGIS（Counterexample-Guided Inductive Synthesis，反例引导归纳合成）**：
   - `人类锚定可信区` → `AI 在 src/ 生成实现` → `7 道确定性门禁裁决` → `精准反例回流给 AI 定向修复` → `100% 绿灯放行`。

---

## 架构总览与信任根隔离

```mermaid
flowchart TD
    subgraph TRUSTED["Trusted Zone (人类维护 · AI 严格只读 · SHA-256 哈希锁死)"]
        M[".vericoding_manifest.json<br/>SHA-256 信任根锚点"]
        G["_vericoding_core/<br/>AST 受控子集守卫 + 篡改检测"]
        C["domain_*/contracts/<br/>Pydantic · Pandera · jaxtyping · Protocol"]
        V["domain_*/verifiers/<br/>StateMachine · 因果反事实 · 暴力 Oracle · CrossHair SMT"]
    end

    subgraph UNTRUSTED["Untrusted Zone (AI 唯一可写区)"]
        S["domain_*/src/core/ (纯逻辑内核)<br/>domain_*/src/shell/ (薄 I/O 外壳)"]
    end

    S --> P["verify_all.py (7 道确定性门禁)"]
    M --> P
    G --> P
    C --> P
    V --> P
    P -->|Fail: 精准行号 / 最小化反例 / SMT 反例| S
    P -->|Pass: 0 概率成分 100% 通过| OK["可合入主干"]
```

---

## 七道确定性校验门禁（`verify_all.py`）

门禁按**由快到慢、短路失败**顺序执行，全程零 LLM 参与：

| 门禁 | 校验引擎 | 核心作用 |
| :--- | :--- | :--- |
| **Gate 0** | `_vericoding_core/manifest_guard.py` | **不可改信任根**：校验全部 `contracts/`、`verifiers/`、配置与守卫文件的 SHA-256 哈希，防止 AI 篡改裁判 |
| **Gate 1** | `_vericoding_core/ast_guard.py` | **AST 受控子集与防作弊**：拦截 `Any`、`cast`、`# type: ignore`、`# noqa`、`eval`/`exec`、反射、警告吞噬、裸 `except`、导入测试库 |
| **Gate 2** | `ruff` | 静态代码规范、强制类型注解（`ANN`）、安全漏洞规则（`S`/Bandit）、禁止盲目捕获异常（`BLE`） |
| **Gate 3** | `pyright --strict` | 非渐进严格静态类型检查（全仓 0 errors） |
| **Gate 4** | `import-linter` | 架构拓扑守护：锁死 `src/core` 不得反向导入 `src/shell` 或 `verifiers`，`contracts` 严格独立 |
| **Gate 5** | `pytest` + `Hypothesis` | 三大业务域的确定性性质验证、状态机模型爆破、反事实防未来数据泄漏、暴力穷举对拍与复杂度门禁 |
| **Gate 6** | `CrossHair` + `Z3 SMT` | （Deep 模式）对核心算法边界进行数学符号执行，在全整数空间穷搜契约反例 |

---

## 三大业务域落地详解

### 1. 后端业务与状态机（`domain_backend_fsm/`）
- **场景**：订单托管与履约有限状态机（`CREATED → PAID → SHIPPED → COMPLETED / CANCELLED / REFUNDED`）。
- **契约与裁判**：
  - `Pydantic v2`（`strict=True, frozen=True, extra="forbid"`）+ `NewType` 品牌类型 + `StrEnum` + `assert_never` 穷尽分支；
  - 显式声明 `DomainError` 异常族（`Exsures` 原则）；
  - `icontract` 强类型命名谓词锚定资金守恒；
  - **`Hypothesis RuleBasedStateMachine`**：内置极简内存参考模型，对引擎轰炸随机合法/非法/重复幂等指令序列，验证每步满足参考等价性、资金总量守恒（`buyer + escrow + merchant == INITIAL_FUNDS`）、托管精确对账与重放幂等性。

### 2. 数据处理与科学计算（`domain_dataproc_scicomp/`）
- **场景**：严格因果时间序列滚动标准化（Rolling Z-Score）与特征矩阵流水线。
- **契约与裁判**：
  - **`Pandera`**：锚定入参/出参表格列名、dtype（`int64`/`float64`）、禁止多余列（`strict=True`）、时间戳严格递增、零 `NaN`/零 `Inf`；
  - **`jaxtyping` + `beartype`**：运行时强制锁死特征矩阵符号化维度 `Float[np.ndarray, "rows 3"]`；
  - **反事实防未来数据泄漏（No Look-Ahead Bias）**：随机篡改任意切分点 $T$ 之后的全部未来数据，断言 $t \le T$ 的所有历史输出**按位完全一致**；
  - **严格浮点异常处理**：全程在 `np.errstate(all="raise")` 下运行（实测中直接捕获并驱使修复了极小浮点数 `~1e-185` 平方触发 IEEE 754 下溢的隐蔽 bug，改用防上溢/下溢的 max-abs 缩放 RMS 算法）；
  - 验证正线性仿射变换不变性（$v' = a \cdot v + b, a > 0$ 时 `zscore` 不变）、常数序列稳定性和输入不可变性。

### 3. 核心算法（`domain_algorithms/`）
- **场景**：$O(N \log N)$ 动态规划 + 二分查找求解加权区间调度（Weighted Interval Scheduling）。
- **契约与裁判**：
  - **暴力穷举差分对拍（Differential Testing / Oracle）**：以极简 15 行 $O(2^N)$ 暴力穷举为真理参考解，`Hypothesis` 生成随机区间集（含端点相接 `end == start`、零权重、乱序、全重叠、空集）逐一对拍，证明全局最优性；
  - **变质测试（Metamorphic Testing）**：验证权重正整数倍缩放 $k$ 倍最优总权精确缩放 $k$ 倍、时间平移不变、输入置换不变；
  - **复杂度与内存门禁**：$N = 2000$ 对抗样本限时 `< 1.0s` 且 `tracemalloc` 峰值 `< 10MB`，阻断隐式 $O(N^2)$ 退化；
  - **L4 符号执行（`CrossHair` + Z3 SMT）**：在 `verifiers/crosshair_targets.py` 中对核心二分查找边界条件做 SMT 数学求解验证。

---

## 目录结构

```text
VeriForge/
├── README.md                          # 总架构文档
├── pyproject.toml                     # [可信区] uv 依赖、ruff、pyright strict、pytest 统一配置
├── verify_all.py                      # [可信区] 7 道确定性校验门禁统一入口
├── .vericoding_manifest.json          # [信任根] 所有可信文件的 SHA-256 不可改锚点
├── _vericoding_core/                  # [可信区] 共享防篡改底座
│   ├── ast_guard.py                   # AST 受控子集与防作弊元校验器
│   └── manifest_guard.py              # SHA-256 信任根完整性校验器
├── domain_backend_fsm/                # [域 1] 后端业务与状态机
│   ├── README.md
│   ├── contracts/order_contract.py    # [可信区] Pydantic strict / Enum / Protocol / 显式异常
│   ├── verifiers/test_order_fsm_pbt.py# [可信区] Hypothesis RuleBasedStateMachine 参考模型
│   ├── verifiers/arch_rules.ini       # [可信区] import-linter 依赖规则
│   └── src/{core,shell}/              # [不可信区 - AI 唯一可写区]
├── domain_dataproc_scicomp/           # [域 2] 数据处理与科学计算
│   ├── README.md
│   ├── contracts/timeseries_contract.py # [可信区] Pandera Schema + jaxtyping 维度契约
│   ├── verifiers/test_timeseries_pbt.py # [可信区] 防未来泄漏 + 仿射不变性 + 数值门禁
│   ├── verifiers/arch_rules.ini         # [可信区] import-linter 依赖规则
│   └── src/{core,shell}/                # [不可信区 - AI 唯一可写区]
└── domain_algorithms/                 # [域 3] 核心算法
    ├── README.md
    ├── contracts/interval_contract.py   # [可信区] 不可变值类型 + 调度合法性谓词
    ├── verifiers/test_interval_oracle.py# [可信区] 暴力对拍 + 变质测试 + 复杂度/内存门禁
    ├── verifiers/crosshair_targets.py   # [可信区] CrossHair Z3 SMT 符号执行目标
    ├── verifiers/arch_rules.ini         # [可信区] import-linter 依赖规则
    └── src/core/                        # [不可信区 - AI 唯一可写区]
```

---

## 快速开始

环境要求：Python 3.12+ 与 [uv](https://docs.astral.sh/uv/)。

```bash
# 1. 安装运行与确定性校验工具链
uv sync --group verify

# 2. 运行快速门禁（Gate 0 ~ Gate 5，适合 AI 迭代中高频触发）
uv run python verify_all.py --mode fast

# 3. 运行全量深度门禁（Gate 0 ~ Gate 6，含 CrossHair + Z3 SMT 符号执行）
uv run python verify_all.py --mode deep
```

### 人类维护信任根工作流
每当**人类**新增或修改 `contracts/`、`verifiers/`、`_vericoding_core/` 或 `pyproject.toml` 后，执行一次锚定命令更新 `.vericoding_manifest.json`：

```bash
uv run python verify_all.py --lock-manifest
```

此后，AI 代理只能修改各域下的 `src/` 目录；若 AI 尝试私自放宽规则或修改测试，Gate 0 会立即报错终止。

---

## License

MIT

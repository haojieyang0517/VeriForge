# 域 1：后端业务与状态机（Order Escrow FSM）

## 1. 校验锚点设计
- **受控静态子集 & 穷尽性**：`OrderStatus(StrEnum)` + `assert_never`、`NewType` 品牌类型、`pyright --strict`。
- **边界数据契约**：`Pydantic v2`（`strict=True, frozen=True, extra="forbid"`），彻底禁止隐式类型转换和脏字段。
- **显式异常规范（源自 CAV 2018 Nagini `Exsures`）**：所有可预见业务失败必须抛出声明的 `DomainError` 子类，绝不允许未声明异常或裸 `except` 逃逸。
- **运行时不变量（Design by Contract）**：`icontract` 强制每步状态迁移满足资金总量守恒。
- **状态机爆破裁判（Oracle）**：`Hypothesis RuleBasedStateMachine` 维护一个极简内存参考模型，对 `OrderEscrowEngine` 生成随机合法/非法/重复幂等指令序列，验证：
  1. 与参考模型 100% 等价；
  2. `buyer_cents + escrow_cents + merchant_cents == INITIAL_FUNDS`；
  3. `escrow_cents` 严格等于所有 `PAID + SHIPPED` 订单金额之和；
  4. 重复 `IdempotencyKey` 重放严格幂等。
- **架构拓扑守护**：`import-linter` 锁死 `src/core` 不得反向依赖 `src/shell` 或 `verifiers`。

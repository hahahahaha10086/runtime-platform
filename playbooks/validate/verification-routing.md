# Verification Routing

## 目的

这个 playbook 根据 claim 本身来选择 case 的验证路径，而不是根据仓库名称来判断。

它用于决定当前轮次应该走 blackbox、whitebox 还是 hybrid，以及当前轮次应该保持低风险 probe 模式，还是进入更强的验证风格。

## 路由输入

路由应基于这些事实：

- `boundary_type`
- `candidate_type`
- `validation_mode`
- `safety_level`

## 路由顺序

建议按这个思考顺序推进：

1. 先完成 claim 标准化。
2. 识别主 boundary type。
3. 确认最小 preconditions。
4. 选择风险最低但仍能证明或证伪该 claim 的路线。
5. 为该路线定义最强可观测 success signal。
6. 只有在这之后，再选择具体 payload 或 action。

## Boundary 提示

- `trust`：通常从 blackbox 开始，常配 `safe-probe`，重点看可信元数据或来源混淆是否改变行为。
- `control`：从能证明攻击者是否能操纵敏感决策的控制路径开始。
- `execution`：优先选择能证明真实执行的路径，而不是只看到类似崩溃的副作用。
- `resource`：先从测量增长的 probe 开始，只有基线清晰后才进入更强验证。
- `data`：先做最小化证明，证明存在未授权读、写或影响。
- `privilege`：只有在 principal / scope 发生明确变化时，才应把结果视为有意义。

## 升级启发式

只有当当前低风险路径无法干净地回答 claim 时，才升级路线。

适合升级的理由：

- claim 看起来合理，但当前观测证据太弱；
- 观测到的行为依赖隐藏实现细节；
- 当前 probe 只能显示症状，无法证明因果。

不适合升级的理由：

- 第一次 probe 比较吵；
- 第一次尝试不够方便；
- 较弱路线没有更强路线那么“刺激”。

## 输出预期

路由结果应该足够清晰，便于直接交给 agent：

- 选择了哪种 mode
- 为什么这个 mode 最合适
- 什么证据可以算成功
- 本轮什么内容必须保持在 scope 之外

## 旧到新的映射

这个 playbook 浓缩了旧的路由材料：

- `references/workflow/verification-routing.md`
- `references/core/verification-model.md` 中与路由相关的部分

---

## Library / Whitebox 旁路路由 (State Machine Bypass)

当满足以下**任一**条件时，状态机将激活 Library 旁路路径：

- `project_classification.project_role` 为 `library` 或 `toolchain`
- `deployment_context.deployment_status` 为 `library-ready` 或 `whitebox-ready`
- `case.validation_mode` 为 `whitebox`（且 deployment_context 不存在可达服务）

### 旁路行为

| 普通路径 | Library 旁路路径 |
|---|---|
| 需要 `run_status=success` | **跳过**，不要求服务进程 |
| 需要 `healthcheck_status=passed` | **跳过**，不进行网络探针 |
| `preferred_validation_mode=blackbox` | **自动切换**为 `whitebox` |
| `reachable=true` | 固定为 `false`（没有 HTTP 端点） |

### 进入 env-ready 的充分条件（Library 模式）

满足以下所有条件即可流转，**无需**服务进程或健康检查：

1. `environment_confirmed = true`
2. `build_status = success`（代码成功编译，或存在可运行的 PoC/测试）
3. `requires_manual_review = false`

### 进入 env-ready 后

状态机会自动将 `case.escalation_level` 设为 `whitebox`，后续 run 类型固定为 `whitebox-analysis`，**不会**发出 `blackbox-verification` 任务。

### Agent 侧 deployment_context 填写要点

当你确认项目是 library 类型，应确保：

```yaml
project_classification:
  project_role: "library"        # 或 toolchain
environment_confirmed: true
build_status: "success"
run_status: "not_applicable"     # 明确标注：无服务进程
healthcheck_status: "not_applicable"
deployment_status: "library-ready"
```

填写 `run_status: "not_applicable"` 是关键——这会触发 `_derive_deployment_status` 推导出 `library-ready`，从而解锁旁路逻辑。

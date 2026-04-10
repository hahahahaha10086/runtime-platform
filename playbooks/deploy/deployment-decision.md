# Deployment Decision

## 目的

这个 playbook 用来帮助 agent 在项目理解基本完成之后，选择最合适的 deploy 路径。

它是策略文档，不是状态机。

## 何时使用

当出现下列情况时，使用这个 playbook：

- 已经足够了解仓库形态，可以开始比较 deploy 选项；
- 存在多个入口点；
- agent 需要在复用、fallback 或人工复核之间做决定；
- deploy 相关事实已经收集齐，且必须选出风险最低的路径。

## 强制前置条件 (Hard Gateway)

在进入任何部署选项比较和决策前，必须强制检查环境探测状态：

1. **环境画像校验**：如果当前项目没有有效的环境画像（通过 `env-probe` 生成），或者是新项目第一次分析，或者是距上次探测环境已过期，**必须先运行完整的 `env-probe`**。只有“已有完整 probe 且环境未变”时才允许跳过。
2. **阻断条件**：如果 `env-probe` 执行失败或未完成，**不允许进行任何后续基于静态代码的猜测和 deploy 判断**。
3. **记录出处**：在开始分析时，必须在 case 的状态报告或上下文中明确记录：“本次 deploy 判断基于 [时间戳/Probe ID] 的探测事实”。不允许基于 `pom.xml` 或静态配置直接猜测本地环境能力。

## Phase 3 Update: Target Selection & Harness Decisions

在面对复杂的 target selection 和候选列表时，遵循以下决策：

- **从 Candidate 列表中决策**：如果 `candidate_targets` 数量大于 1，优先选择最直接暴露目标漏洞模块、配置最清晰（如明文暴露端口）的那个子目录（例如 `example-solon-test`）。
- **处理 `needs-harness-selection`**：当识别到仓库为纯 library 且根目录无法直接部署时，必须找到一个最小化的测试脚手架（harness）作为新的 `deploy_target_path`。

## 决策优先级

优先顺序建议如下：

1. 基于确定的 `deploy_target_path` 寻找现成入口点（而不是盲目执着于 Repo Root）。
2. 复用该 Target 下现成的官方入口点。
3. 复用仓库原生且已有文档说明的入口点。
4. 复用已有文档说明的构建或脚本流程。
5. 如果路径含糊或风险过高，则回退到人工复核。

## 比较什么

在做路径选择之前，先比较这些信号：

- 入口点类型
- 仓库架构
- 环境兼容性
- 可用权限
- Docker / Compose 可用性
- 证据质量
- 该路径是否属于官方或 repo-native

## 指导原则

- 如果存在且兼容，优先 `existing-compose`。
- 当 `existing-dockerfile` 明确由仓库自身维护且稳定时，优先它。
- 如果仓库文档把 `makefile` 或 `script` 写成主流程，则优先它们。
- 除非所有已有文档入口点都缺失或不可用，否则避免生成新产物。
- 桌面应用和 CLI 工具必须区别于 web service 处理。
- monorepo 和单服务仓库必须用不同视角处理。

## 输出形状

这个 playbook 应帮助 agent 清楚说明：

- 为什么选择了某条策略；
- 最终选择了什么；
- 哪些地方被阻塞；
- 接受了什么风险；
- 是否需要人工复核。

## 不在范围内

不要在这里放入：

- case 生命周期逻辑
- retry 逻辑
- escalation 阈值
- deploy 结果消费
- validate 决策

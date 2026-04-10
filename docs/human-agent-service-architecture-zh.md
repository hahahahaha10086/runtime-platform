# Runtime Platform 角色架构草案

## 1. 文档目的

本文用于明确 `runtime-platform` 在“目标项目本机部署 + 漏洞验证”场景下的核心角色、职责边界、数据流和控制流。

它重点回答以下问题：

- 你、我、部署服务、漏洞验证服务分别扮演什么角色
- `skill`、`agent`、`LLM`、`MCP` 的本质区别是什么
- 为什么系统应该采用“主控 agent + 编排内核 + 专用执行服务”的形态
- 后续服务化和 MCP 化时，哪些能力应该下沉，哪些能力不应该混在一起

---

## 2. 一句话架构

推荐的总体架构是：

**由人定义目标与边界，由主控 agent 负责协调，由 runtime orchestrator 负责流程，由部署/验证服务负责执行，由 contract 保证阶段之间可衔接。**

---

## 3. 角色定义

### 3.1 你：任务所有者（Task Owner）

你在系统中的角色不是逐步操作员，而是任务所有者与风险边界定义者。

你负责：

- 提供目标项目源码
- 提供漏洞文档、报告、PoC 线索或验证目标
- 定义允许和禁止的动作边界
- 决定是否允许 destructive validation、whitebox、人工复核
- 在系统无法自动收敛时做最终判断

你不需要负责：

- 逐步指挥 deploy 或 validate 的每一个细节
- 手动维护 case 状态机
- 在每一轮重试之间人工传递上下文

### 3.2 我：主控 Agent（Control Tower Agent）

我在系统中的最佳定位是主控 agent，而不是部署服务本身或验证器本身。

我负责：

- 理解你的目标、边界和当前上下文
- 结合 `skills` 与 `playbooks` 进行策略判断
- 调用 MCP tools 或本地能力完成阶段性任务
- 解读 deploy / validate 的结果
- 协调 `orchestrator`、部署服务和漏洞验证服务之间的衔接
- 对异常、升级、终态做高层判断建议

我不负责：

- 长期保存系统级状态
- 直接替代部署服务或验证服务
- 自己充当唯一的事实存储层

### 3.3 Deploy Service：部署执行服务

部署服务的本质是“面向目标源码的本机部署执行器”。

它负责：

- 分析项目技术栈、构建方式和入口
- 选择本机部署路径
- 安装依赖、准备运行条件、启动目标服务
- 进行健康检查与基础连通性确认
- 生成可供验证阶段消费的 `deployment_context`
- 采集部署阶段证据，例如日志、命令、端口、进程信息

它不负责：

- 判定漏洞是否成立
- 控制全局 case 状态机
- 直接做终态决策

### 3.4 Validation Service：漏洞验证服务

漏洞验证服务的本质是“面向漏洞 claim 的验证执行器”。

它负责：

- 读取漏洞文档、验证目标和 `deployment_context`
- 选择 blackbox / whitebox / hybrid 路径
- 执行验证动作
- 采集验证证据
- 输出结构化验证结果与建议动作

它不负责：

- 目标项目如何部署
- 全局重试计数和终态推进
- 替代 orchestrator 做流程编排

### 3.5 Runtime Orchestrator：流程编排内核

`runtime-platform/orchestrator` 的本质是状态机和流程控制器。

它负责：

- 初始化和恢复 workspace
- 维护 `case`、`run`、`result` 等状态对象
- 决定当前处于 deploy、validate 还是 manual review 阶段
- 管理 retry、escalation、terminal decision
- 生成当前轮 `next_instruction`
- 消费 deploy / validate 返回的结构化结果

它不负责：

- 真正去部署目标项目
- 真正去执行漏洞验证
- 在领域细节上替代 deploy/validate 专业能力

### 3.5.1 主控 Agent 与 Orchestrator 的决策分界

为了避免主控 agent 与 orchestrator 在实际实现中边界模糊，建议采用以下规则：

- 凡是涉及 case 生命周期推进的决定，必须由 orchestrator 生效
- 凡是涉及 retry、escalation、terminal state 的决定，必须由 orchestrator 生效
- 凡是涉及“当前轮应该调用哪个工具、读取哪些材料、采用哪种局部验证路径”的判断，可以由主控 agent 负责
- 凡是 deploy / validate service 返回的局部建议动作，只能作为输入信号，不能直接修改全局状态

换句话说：

- 主控 agent 负责“本轮怎么做”
- orchestrator 负责“系统下一轮是什么、为什么”

如果某个决定会影响以下内容之一，应默认进入 orchestrator 状态机，而不是由 agent 直接落盘为最终结论：

- `case.state`
- `case.verdict`
- `retry_count`
- `escalation_level`
- 是否进入 `manual-review`、`parked`、`confirmed`、`rejected`

### 3.6 Skill：方法论与执行规范

`skill` 的本质不是服务，而是可复用的方法论、任务执行规范和领域约束。

它负责告诉 agent：

- 当前这类任务该看哪些信息
- 该如何思考和推进
- 输出应该满足什么结构
- 哪些行为禁止发生

它不负责：

- 保存系统全局状态
- 执行可审计的外部动作
- 决定 case 的生命周期

### 3.7 LLM：推理内核

LLM 的本质是推理和生成引擎。

它擅长：

- 理解非结构化材料
- 在信息不完备时做推断
- 生成计划、判断和解释

它不擅长天然保证：

- 长时状态一致性
- 严格流程控制
- 事务性和可审计性

因此，LLM 应当成为 agent 的认知内核，而不是整个系统的唯一控制层。

### 3.8 MCP：能力暴露层

MCP 的本质是协议化的能力桥接层。

它负责：

- 让外部服务以标准工具、资源、模板的形式暴露能力
- 让 agent 能发现“有哪些可用能力”
- 让部署、验证、日志、工件等能力可被统一调用

MCP 本身不等于 agent，也不等于 skill。它解决的是“连接和标准化调用”，不是“智能决策”。

---

## 4. 推荐的系统关系

推荐的系统关系如下：

```text
你（任务所有者）
  |
  | 目标、源码、漏洞文档、风险边界、人工复核
  v
主控 Agent（我）
  |
  | 读取状态、应用 skills、做判断、调用能力
  v
Runtime Orchestrator
  |
  | 状态推进、重试、升级、终态控制
  v
MCP Tools Layer
  |-----------------------|
  |                       |
  v                       v
Deploy Service      Validation Service
  |                       |
  v                       v
目标项目源码           已部署环境 + 漏洞文档
```

这是一种“单脑 + 多手”的架构：

- 主控 agent 是脑
- orchestrator 是流程骨架
- deploy/validate service 是手脚
- MCP 是神经连接
- 你是任务 owner 和最终兜底者

---

## 5. 核心数据流

### 5.1 输入侧

系统的原始输入主要来自你：

- 目标项目源码路径
- 漏洞文档或验证线索
- 安全边界和执行约束

### 5.2 中间桥接层

系统最关键的中间对象不是“部署命令是否成功”，而是：

**`deployment_context`**

它是 deploy 阶段与 validate 阶段之间的桥梁。  
deploy 阶段真正的目标不是“把项目跑起来”本身，而是“生成可供验证阶段直接消费的上下文”。

### 5.3 输出侧

验证阶段输出的核心对象是：

- `result`
- `evidence`
- `output_files`
- `suggested_next_action`

这些结构化对象被 orchestrator 消费后，系统才能稳定决定下一步是重试、升级 whitebox、人工复核还是终止 case。

---

## 6. 核心控制流

推荐的控制流如下：

1. 你提供目标项目、漏洞文档和风险边界
2. 主控 agent 创建或初始化 case
3. orchestrator 将 case 推进到 deploy 阶段
4. 主控 agent 通过 MCP 调用部署服务
5. 部署服务完成本机部署并输出 `deployment_context`
6. orchestrator 检查 `deployment_context` 是否满足验证前置条件
7. 若满足，则推进到 validate 阶段
8. 主控 agent 通过 MCP 调用漏洞验证服务
9. 验证服务输出结构化结果、证据和建议动作
10. orchestrator 消费结果并决定重试、升级、人工复核或终态
11. 主控 agent 将当前阶段、结论和风险解释给你

---

## 7. 为什么关键桥接对象是 deployment_context

在当前场景中，部署和验证不是两个天然连通的动作。

部署阶段回答的是：

- 目标项目怎么在本机运行
- 服务是否真的可访问
- 依赖是否就绪
- 入口、端口、凭证、日志在哪里

验证阶段回答的是：

- 漏洞 claim 是否可被证实或证伪
- 采用 blackbox 还是 whitebox
- 证据强度是否足够

如果 deploy 阶段没有稳定地产出标准化上下文，validate 阶段就会被迫重复猜测：

- 应该访问哪个地址
- 是否需要登录
- 是否存在测试账号
- 能否做白盒调试
- 日志和工件在哪里

这会导致自动化不稳定、重复推断、错误率上升。

因此，系统演进的关键不是单纯增强 deploy skill 或 validate skill，而是把 deploy 阶段输出的 `deployment_context` 做成稳定 contract。

---

## 8. MCP 侧是否需要 Agent

推荐默认方案是：

**MCP 侧主要提供“可调用能力”，而不是复制一套完整的全局 agent。**

原因如下：

- 全局决策权应该保持单点清晰
- 双脑系统容易造成状态不一致
- 错误归因和审计会变得困难
- orchestrator 的状态机不应被多个智能体同时修改

因此，更稳的边界是：

- 主控 agent 负责全局判断和协调
- MCP 暴露 deploy / validate / artifacts / status 等工具能力
- deploy / validate service 专注局部执行
- orchestrator 继续掌握全局流程

只有在某些非常窄、非常专业的子任务中，MCP 侧才可以考虑封装局部 agent，例如：

- 复杂部署策略生成
- exploit payload 变体推导
- 白盒 trace 自动归因

即便如此，这类局部 agent 也不应掌握全局 case 生命周期。

---

## 9. 推荐的职责边界

### 9.1 应由主控 agent 决定的内容

- 当前任务目标的理解
- 当前阶段该调用哪个能力
- 在多个候选工具之间如何选择
- 如何解释结果并向你反馈
- 是否建议升级到人工复核

### 9.2 应由 orchestrator 决定的内容

- 当前 case 所处状态
- retry 次数是否耗尽
- 是否升级到 whitebox
- 是否进入 manual review、parked、confirmed、rejected

### 9.3 应由 deploy service 决定的内容

- 目标项目的本机部署路径
- 启动方式、依赖准备方式、健康检查方式
- 部署阶段证据的采集方式

### 9.4 应由 validation service 决定的内容

- blackbox / whitebox 的执行动作
- 证据采集方式
- 当前 claim 的局部结论和建议动作

---

## 10. 推荐的工程分层

建议将未来系统稳定分为以下几层：

### 10.1 人机协作层

- 你
- 主控 agent

### 10.2 编排层

- `runtime-platform/orchestrator`

### 10.3 协议层

- `case`
- `run`
- `deployment_context`
- `result`
- `evidence`

### 10.4 能力暴露层

- MCP server
- tools
- resources

### 10.5 执行层

- deploy service
- validation service

### 10.6 资产层

- workspace
- logs
- artifacts
- reports

---

## 11. 对后续演进的直接指导

基于本架构，后续优先级建议如下：

### 第一优先级

打磨 `deployment_context`，让 deploy 阶段稳定地产出 validate 阶段可直接消费的上下文。

### 第二优先级

继续强化 orchestrator 对状态、重试、升级和终态的控制边界，避免把全局流程逻辑重新塞回 skills 或服务内部。

### 第三优先级

将 deploy / validate 的执行能力逐步服务化，再通过 MCP 统一暴露为 discoverable tools。

### 第四优先级

在需要时引入局部 agent 型子能力，但始终避免产生多个共享全局决策权的“大脑”。

---

## 12. 总结

对于本项目，最合理的架构不是“让一个万能 agent 直接完成全部工作”，而是：

- 人负责目标与边界
- 主控 agent 负责理解、协调和解释
- orchestrator 负责流程与状态机
- deploy service 负责本机部署
- validation service 负责漏洞验证
- MCP 负责把执行能力标准化暴露出来
- contract 负责让各阶段稳定衔接

最终应长期坚持的设计原则是：

**由人定义目标，由 agent 负责协调，由 orchestrator 负责流程，由服务负责执行，由 contract 保证可衔接。**

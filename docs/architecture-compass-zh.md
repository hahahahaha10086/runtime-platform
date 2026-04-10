# Runtime Platform 架构与计划罗盘

## 1. 文档目的

这份文档用于从全局视角说明当前 `runtime-platform/` 重构的目标、分层、运行逻辑和整体计划。

它回答的不是某个单点实现细节，而是下面这些问题：

- 我们到底在重构什么
- 新系统的核心架构是什么
- deploy、validate、contract、orchestrator 之间怎么协作
- 旧目录和新目录是什么关系
- 后续应该按什么顺序继续推进

## 2. 总体目标

本次重构的目标不是“再写一套更大的 skill”，而是把原先依赖大 prompt、重型 `SKILL.md`、上下文记忆推进的流程，改造成一个由外部编排器驱动、以结构化 contract 为桥、以 agent 能力为执行核心的运行时平台。

目标可以概括为一句话：

**保留 agent 和大模型的认知能力，把流程控制、状态推进、失败升级、终止条件外置到 Python orchestrator。**

## 3. 核心设计原则

### 3.1 大模型负责当前轮，不负责全局流程记忆

agent 继续负责：

- 仓库理解
- 部署路径判断
- 黑盒验证
- 白盒分析
- 证据解释
- 结构化结果输出

但 agent 不再负责：

- 当前系统在哪个阶段
- 下一轮做什么
- 失败是否计数
- 是否升级 whitebox
- 是否终止 case

### 3.2 skill 保留，但角色收缩

skill 仍然是必须保留的，只是它不再承担状态机职责。

现在的职责分层是：

- `skills/`：运行时主入口，提供 deploy/validate 两侧的当前轮工作指引
- `capabilities/`：能力层索引，承接旧知识资产中的高频原子能力
- `playbooks/`：策略层，负责路径偏好和失败解释
- `contracts/`：结构化协议
- `orchestrator/`：Python 编排与状态推进

### 3.3 一切跨阶段协作都通过 contract

当前系统采用文件级 contract 作为 Python orchestrator 与 agent 之间的桥接层。

这不是因为系统最终想“靠文档运行”，而是因为当前模式下：

- orchestrator 是一个 Python 进程
- agent 是外部执行者
- 两者之间需要稳定、可恢复、可审计的中间协议

所以当前的桥接载体是：

- `case.json`
- `run.json`
- `deployment_context.yaml`
- `next_instruction.md`
- `result.json`

## 4. 运行时总体架构

平台当前由五层组成。

### 4.1 Capability Layer

职责：

- 保存原子知识能力
- 让 agent 在当前轮知道“这类问题怎么做”

当前目录：

- `runtime-platform/capabilities/deploy/`
- `runtime-platform/capabilities/validate/`

典型内容：

- deploy 的 artifact / architecture / entrypoint / env-probe / guard
- validate 的 case normalization / verification routing / evidence strength / whitebox analysis

### 4.2 Skill Layer

职责：

- 作为运行时主入口 skill
- 告诉 agent 当前轮应该如何阅读上下文、使用能力和输出结果

当前目录：

- `runtime-platform/skills/deploy/deploy-skill.md`
- `runtime-platform/skills/validate/validate-skill.md`

### 4.3 Playbook Layer

职责：

- 给当前轮的路径选择提供策略偏好
- 给失败解释和 whitebox 分析提供判断框架

当前目录：

- `runtime-platform/playbooks/deploy/`
- `runtime-platform/playbooks/validate/`

### 4.4 Contract Layer

职责：

- 定义 orchestrator 与 agent 的稳定读写协议
- 定义 deploy 与 validate 之间的桥接事实

当前目录：

- `runtime-platform/contracts/`

当前核心 contract：

- `case.schema.json`
- `run.schema.json`
- `result.schema.json`
- `deployment-context.schema.json`
- `next-instruction.template.md`

### 4.5 Orchestrator Layer

职责：

- 初始化 workspace
- 维护状态
- 生成 instruction
- 消费 result
- 管理 retry 和 escalation
- 控制终止

当前目录：

- `runtime-platform/orchestrator/`

## 5. 当前闭环的工作方式

### 5.1 单 case 回合制

目前采用的是最小可运行模型：

1. 初始化或恢复一个 case workspace
2. 读取 `case.json`、`run.json`
3. 生成一个 `next_instruction.md`
4. 等待 agent 执行并写出 `result.json`
5. orchestrator 消费结果
6. 更新状态并决定下一轮

### 5.2 当前编排定位

当前不是全自动无人值守调度平台，而是：

**agent-native 的受控运行时。**

也就是说：

- agent 仍然是主要执行者
- orchestrator 主要负责控节奏、控状态、控升级
- contract 负责承上启下

## 6. 新旧目录关系

当前结构不是“直接替换旧目录”，而是“先立新平台，再逐步迁移旧资产”。

### 6.1 旧 deploy 目录

- `deploy_auto_skills/`

当前角色：

- 保留 deploy 侧历史能力资产
- 保留生态经验、foundation、env-probe、旧 playbooks、registry 文档

### 6.2 旧 validate 目录

- `vuln-validation-model/`

当前角色：

- 保留 validate 侧 references、templates、workspace assets、integration 文档

### 6.3 新 runtime 目录

- `runtime-platform/`

当前角色：

- 承接新架构
- 承接新 contract
- 承接 Python orchestrator
- 承接新的 skill/playbook/capability 入口

## 7. 当前已经确定的边界

### 7.1 skill / playbook 不再负责

- case state 迁移
- retry 计数
- escalation 阈值
- next instruction 生成
- terminal decision
- result consumption

### 7.2 orchestrator 不替代

- deploy 领域判断
- validate 领域判断
- 证据解释
- payload 推理
- whitebox 机制分析

也就是说：

**orchestrator 负责流程，agent 负责专业执行。**

## 8. 推荐阅读顺序

如果要先抓全局，再看落地，推荐这样读：

1. `runtime-platform/README.md`
2. `runtime-platform/docs/runtime-orchestrator.md`
3. `runtime-platform/docs/skill-boundaries-v1.md`
4. `runtime-platform/docs/migration-map.md`
5. `runtime-platform/skills/deploy/deploy-skill.md`
6. `runtime-platform/skills/validate/validate-skill.md`
7. `runtime-platform/capabilities/deploy/README.md`
8. `runtime-platform/capabilities/validate/README.md`

## 9. 总体推进计划

当前建议按四段推进。

### 第一阶段：架构拆分

目标：

- 从旧 skill 中拆出 runtime 职责
- 建立新的 `runtime-platform/`
- 定义 contract
- 建立 orchestrator 骨架

### 第二阶段：迁移桥建立

目标：

- 建立新旧目录映射
- 回写旧入口文档
- 建立新的 skills / capabilities / playbooks 入口

### 第三阶段：能力层继续下沉

目标：

- 把 deploy / validate 的高频能力从“索引级”继续拆到更细粒度
- 让 runtime instruction 对这些能力引用更精确

### 第四阶段：编排增强

目标：

- 细化 deploy 失败分类
- 细化 validate verdict 和 evidence 规则
- 增强自动测试
- 为后续 API 化桥接预留稳定接口

## 10. 当前结论

当前这次重构已经不再是“改一份 skill 文档”，而是在逐步建立一个新的运行时平台。

你现在应该把它理解成：

- 旧目录仍然是知识资产库
- 新目录是运行时平台
- orchestrator 已经起骨架
- contracts 已经成型
- 技能入口已经迁移
- 真正的深层资产重构还会继续

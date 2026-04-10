# 运行时平台 (Runtime Platform)

`runtime-platform/` 是用于目标项目本地部署和漏洞验证的运行时框架。

当前 v1 版本的日标不是将所有智能打包到一个大提示词中，而是将系统划分为明确的责任层：

- `orchestrator/` 处理状态、重试、升级和终止决策
- `contracts/` 定义各阶段之间的结构化协议
- `skills/`、`capabilities/` 和 `playbooks/` 包含领域方法和执行指南
- `workspace-template/` 和 `workspaces/` 保存运行时上下文、结果和证据

## 目录结构 (Directory Layout)

- `capabilities/`
  原子级的部署 / 验证知识和能力指导
- `contracts/`
  结构化契约，例如 `case`、`run`、`result` 和 `deployment_context`
- `docs/`
  架构、边界、迁移说明和使用指南
- `orchestrator/`
  Python 运行时编排核心
- `playbooks/`
  关于路由、故障解释和白盒分析的策略提示
- `skills/`
  运行时入口点技能
- `workspace-template/`
  单例工作空间 (case workspace) 模板
- `workspaces/`
  用于演示或实际案例的运行时目录

## 核心循环 (Core Loop)

v1 版本使用基于文件的单例编排循环：

1. 初始化或恢复案例工作空间 (case workspace)
2. 读取 `context/case.json` 和 `context/run.json`
3. 生成 `instructions/next_instruction.md`
4. 等待外部智能体或服务写入 `results/result.json`
5. 消耗结果并更新状态
6. 决定重试、升级、人工审核或进入终止状态

## 核心文档 (Key Docs)

- `docs/architecture-compass-zh.md`
  架构和规划概述
- `docs/deployment-context-contract-zh.md`
  版本化的 `deployment_context` 契约、桥接字段和兼容性规则
- `docs/human-agent-service-architecture-zh.md`
  人员 / 智能体 / 编排器 / MCP / 部署 / 验证的角色架构
- `docs/progress-compass-zh.md`
  进度和后续规划概述
- `docs/runtime-orchestrator.md`
  运行时控制边界
- `docs/service-storage-architecture-zh.md`
  服务时代的数据库、制品存储和工作空间分层
- `docs/sqlite-schema-draft-zh.md`
  优先使用 SQLite 的数据库架构草案
- `docs/skill-boundaries-v1.md`
  技能、剧本和编排器之间的责任边界
- `docs/migration-map.md`
  从旧结构到新结构的高级映射
- `docs/deploy-migration-map.md`
  部署侧的迁移映射
- `docs/validate-migration-map.md`
  验证侧的迁移映射
- `docs/quickstart-usage.md`
  运行时使用和快速上手指南

## 当前定位 (Current Positioning)

`runtime-platform` 目前更接近于一个“智能体原生的受控运行时 (agent-native controlled runtime)”，而不是一个最终的无人值守平台。

它已具备以下基础：

- 结构化的 `case / run / result` 契约
- 从部署到验证的阶段推进
- 黑盒重试和白盒升级
- 诸如 `manual-review`（人工审核）、`parked`（搁置）、`confirmed`（已确认）和 `rejected`（已拒绝）等终止状态

自然的下一步计划是：

1. 稳定 `deployment_context`，以便部署环节生成的上下文可以直接被验证环节使用
2. 加强编排器状态和升级控制
3. 逐步将部署 / 验证能力服务化
4. 将产生的能力作为标准化的 MCP 工具公开

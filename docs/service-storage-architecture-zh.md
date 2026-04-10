# Runtime Platform 服务化存储架构草案

## 1. 文档目的

本文用于回答 `runtime-platform` 在从“文件驱动运行时”演进到“服务化运行时”之后，状态数据、证据工件和 workspace 应该如何分层存储。

它重点回答以下问题：

- 服务化之后是否应该引入数据库
- 哪些数据适合进入数据库
- 哪些内容应继续保留为文件或对象存储
- 现有 `workspace` 是否还需要保留
- 如何从当前文件驱动模型平滑迁移到 `DB + Artifact Storage`

---

## 2. 核心结论

一旦系统进入服务化阶段，**单纯依赖文件作为主状态源通常不再合适**。

推荐采用如下双层存储模型：

- **数据库**：存状态、关系、索引、审计、调度信息
- **文件系统或对象存储**：存日志、证据、报告、附件和原始工件

换句话说：

**状态进数据库，工件留文件；文件不再是主状态源，而是证据层和回放层。**

---

## 3. 为什么文件不再适合作为主状态源

在文件驱动阶段，`case.json`、`run.json`、`result.json` 非常适合快速搭建最小闭环。

但在服务化阶段，如果仍将这些文件作为系统的唯一主状态源，会逐步暴露以下问题：

- 并发更新难以保证一致性
- 多服务实例共享状态会变得困难
- 查询、筛选、分页和统计能力很弱
- 无法稳定表达事务性状态变更
- 审计和回溯成本高
- 很难支持多用户、多 case 并行运行
- 很难将 orchestrator、deploy service、validation service 解耦为独立进程或服务

因此，服务化后不宜再用文件承担“全局真相源”的角色。

---

## 4. 为什么文件仍然有价值

即使状态迁移到数据库，文件或对象存储仍然非常重要。

因为漏洞验证和部署过程中会天然产生大量“大对象”与“原始证据”：

- 启动日志
- 部署日志
- 抓包文件
- 截图
- 报告草稿
- 最终报告
- 生成的 PoC
- payload 文件
- 白盒分析附件
- 中间调试产物

这类内容通常具有以下特点：

- 体积可能较大
- 结构不固定
- 更适合直接归档、下载和打包
- 不适合作为高频更新的事务状态

因此，这类数据更适合继续作为文件或对象存储中的工件存在。

---

## 5. 推荐存储分层

### 5.1 数据库层

数据库负责存储：

- case 主状态
- run 与 task 状态
- retry 和 escalation
- 人工复核状态
- tool / MCP 调用记录
- 状态迁移审计
- `deployment_context` 的结构化内容
- `validation_result` 的结构化内容
- artifact 元数据与索引

### 5.2 Artifact Storage 层

Artifact Storage 负责存储：

- 日志
- 证据文件
- 报告草稿
- 报告附件
- PoC 文件
- payload
- 白盒分析产物
- 工具输出原文

在本地开发阶段，Artifact Storage 可以直接使用磁盘目录。  
后续如果需要远程部署或多实例共享，可以切换到 MinIO / S3 一类对象存储。

### 5.3 Workspace 层

`workspace` 仍建议保留，但职责应调整为：

- 调试视图
- 回放视图
- 当前 case 的本地镜像
- 给 agent 或人工查看的上下文导出层

也就是说，`workspace` 不再是主状态源，而是面向调试、审计和人工检查的运行镜像。

---

## 6. 哪些数据适合进数据库

以下数据建议进入数据库：

### 6.1 Case 级数据

- case 标识
- 源码路径引用
- 漏洞文档引用
- 当前状态
- 当前 verdict
- 验证模式
- 安全级别
- escalation level
- retry count
- 当前活跃 run

### 6.2 Run / Task 级数据

- run 标识
- 所属 case
- 当前 phase
- task type
- 当前状态
- 开始时间、结束时间
- 失败原因
- 建议下一步动作

### 6.3 结构化上下文与结果

- `deployment_context`
- `validation_result`
- findings 的结构化表示
- confidence
- evidence 的索引信息

### 6.4 流程与审计数据

- 状态迁移历史
- 人工复核记录
- orchestrator 触发记录
- MCP / tool 调用历史

---

## 7. 哪些内容适合继续保留为文件

以下内容建议继续落到文件或对象存储：

- 原始日志
- 大型输出文件
- 二进制证据包
- 抓包、截图、录屏
- 生成的脚本和 payload
- 临时中间结果
- 导出的 Markdown / HTML / PDF 报告

数据库中只需要保存这些工件的索引信息，不建议直接保存工件正文。

---

## 8. 推荐的数据库模型

下面给出一版偏务实、便于快速落地的数据库模型草案。

### 8.1 `cases`

用于保存 case 主状态。

建议字段：

- `id`
- `case_code`
- `source_project_path`
- `vuln_doc_ref`
- `state`
- `verdict`
- `boundary_type`
- `validation_mode`
- `safety_level`
- `retry_count`
- `escalation_level`
- `current_run_id`
- `created_at`
- `updated_at`

### 8.2 `runs`

用于保存阶段级执行记录。

建议字段：

- `id`
- `case_id`
- `phase`
- `task_type`
- `status`
- `retry_count`
- `started_at`
- `finished_at`
- `failure_reason`
- `suggested_next_action`
- `created_at`
- `updated_at`

### 8.3 `deployment_contexts`

这是 deploy 阶段和 validate 阶段之间的关键桥接表。

建议字段：

- `id`
- `case_id`
- `run_id`
- `project_root`
- `runtime_stack_json`
- `deployment_json`
- `dependencies_json`
- `auth_json`
- `verification_ready_json`
- `artifacts_json`
- `created_at`
- `updated_at`

### 8.4 `validation_results`

用于保存验证阶段的结构化结论。

建议字段：

- `id`
- `case_id`
- `run_id`
- `status`
- `verdict`
- `confidence`
- `summary`
- `findings_json`
- `evidence_json`
- `suggested_next_action`
- `created_at`

### 8.5 `artifacts`

用于保存工件索引，而不是工件内容本身。

建议字段：

- `id`
- `case_id`
- `run_id`
- `artifact_type`
- `storage_type`
- `storage_path`
- `file_name`
- `mime_type`
- `size_bytes`
- `hash`
- `description`
- `created_at`

### 8.6 `state_transitions`

用于保存状态迁移审计。

建议字段：

- `id`
- `case_id`
- `from_state`
- `to_state`
- `reason`
- `trigger_source`
- `trigger_ref`
- `created_at`

### 8.7 `tool_invocations`

用于保存 MCP / tool / service 调用审计。

建议字段：

- `id`
- `case_id`
- `run_id`
- `tool_name`
- `request_payload_json`
- `response_summary`
- `status`
- `started_at`
- `finished_at`

---

## 9. 为什么建议先用 JSON / JSONB 存复杂对象

在当前阶段，`deployment_context` 和 `validation_result` 仍处于快速演进期。

如果一开始就过度拆表，会导致：

- schema 频繁变更
- 迁移成本偏高
- 早期演化阻力增加

因此更稳妥的做法是：

- 把高频查询字段单独抽出来
- 把复杂结构先落在 `json/jsonb`

例如：

- `runtime_stack_json`
- `deployment_json`
- `verification_ready_json`
- `findings_json`
- `evidence_json`

待模型稳定后，再逐步拆分成更细的关系表。

---

## 10. Workspace 在服务化后的角色

未来的 `workspace` 依然有价值，但角色需要重新定义。

推荐定位如下：

- `context/`
  从数据库和服务状态导出的当前快照
- `instructions/`
  当前轮 agent 或执行器可读的说明文件
- `results/`
  本轮结果的原始快照
- `evidence/`
  当前 case 的工件落点
- `summaries/`
  报告草稿、摘要、人工可读结论

因此，workspace 更像是：

**数据库状态和证据工件在本地文件系统中的可读镜像。**

---

## 11. 服务层建议拆分

服务化后，建议将存储与业务访问拆成明确的服务组件。

### 11.1 `CaseService`

负责：

- 创建 case
- 更新 case 主状态
- 查询 case

### 11.2 `RunService`

负责：

- 创建 run
- 更新 run 状态
- 记录 retry 与完成状态

### 11.3 `DeploymentContextService`

负责：

- 保存部署上下文
- 读取部署上下文
- 判断验证前置条件是否满足

### 11.4 `ValidationResultService`

负责：

- 保存验证结果
- 读取验证结果
- 提取结构化 verdict 与建议动作

### 11.5 `ArtifactService`

负责：

- 管理工件元数据
- 将文件写入本地或对象存储
- 返回工件索引与可追踪路径

### 11.6 `OrchestratorService`

负责：

- 读取数据库状态
- 推进状态机
- 生成下一轮任务

这里的 `OrchestratorService` 是编排层服务，而不是独立存储实体。  
它通常直接组合 `CaseService`、`RunService`、`DeploymentContextService`、`ValidationResultService` 和 `ArtifactService`，因此不需要专门的 `orchestrator` 表。

当前代码侧已经开始落一个轻量 SQLite 骨架，入口位于 `runtime-platform/orchestrator/services/sqlite_store.py`，它会作为后续双写和状态镜像的基础。

---

## 12. 推荐的迁移路线

不建议一次性推翻文件驱动方案。  
推荐采用三步迁移。

### 第一阶段：双写

保持当前 workspace 文件结构不变，同时新增数据库写入：

- `case`
- `run`
- `deployment_context`
- `validation_result`
- `artifact index`

这一步的目标是：

- 不影响已有流程
- 开始积累服务化所需的数据模型
- 验证表结构是否合理

### 关于 `tool_invocations.response_summary`

`tool_invocations` 中的 `response_summary` 应只保存简短摘要，不应保存完整原始响应。

建议约束为：

- 原始响应在进入数据库前截断到固定大小，例如 `4 KB` 或 `8 KB`
- 更完整的原始输出写入 artifact 文件
- 数据库中只保留摘要、状态和 artifact 索引

这样可以避免调用审计表随着日志型输出不断膨胀。

### 第二阶段：数据库成为主状态源

让 orchestrator 优先从数据库读取和更新状态。

此时：

- 文件不再决定真实状态
- workspace 主要作为快照和审计镜像
- service 之间通过数据库和 artifact index 协作

### 第三阶段：Artifact Storage 抽象化

将当前本地文件路径抽象成统一的 `ArtifactStore` 接口：

- 本地开发时使用磁盘目录
- 服务化部署时可切换到 MinIO / S3

这样可以在不改变业务层逻辑的情况下切换底层存储实现。

---

## 13. 推荐的技术选择

对当前项目阶段，推荐优先使用：

- **SQLite**
  作为第一阶段的状态数据库
- **本地文件系统**
  作为第一阶段的 artifact store
- **MinIO / S3 兼容对象存储**
  作为后续可扩展的 artifact backend
- **PostgreSQL**
  作为在并发、共享写和多用户协作需求上升后的升级选项

这是一条更贴合当前阶段的演进路线：

- 先用 SQLite 低成本跑通服务化闭环
- 再在需要时迁移到 PostgreSQL

它兼顾了实现复杂度、稳定性和后续扩展性。

---

## 14. 与 MCP 化的关系

当系统演进到服务化之后，MCP 的职责会更清晰。

MCP 不再需要直接围绕文件做大量操作，而可以围绕服务暴露高层工具，例如：

- `create_case`
- `get_case`
- `start_next_run`
- `submit_deployment_context`
- `get_deployment_context`
- `submit_validation_result`
- `get_case_artifacts`
- `transition_case_if_ready`

此时数据库负责稳定状态，Artifact Storage 负责稳定工件，MCP 只负责把这些能力协议化暴露给 agent。

---

## 15. 总结

对于 `runtime-platform` 的服务化演进，最合理的存储方向不是“把文件全部换成数据库”，而是：

- 用数据库承载状态和关系
- 用文件或对象存储承载证据和工件
- 让 workspace 保留为调试与回放镜像
- 让 orchestrator 从数据库驱动流程推进

应该长期坚持的存储原则是：

**DB 管任务和状态，Artifact Storage 管证据和产物，Workspace 管调试和回放视图。**

# Runtime Platform SQLite Schema 草案

## 1. 文档目的

本文给出一版适合 `runtime-platform` 当前阶段的 SQLite 数据库设计草案。

设计目标是：

- 先让服务化版本有稳定的状态存储
- 保持实现简单，便于本机运行和快速迭代
- 与现有文件版 workspace 模型兼容
- 为后续迁移到 PostgreSQL 预留空间

---

## 2. 为什么当前阶段可以优先用 SQLite

对当前项目来说，SQLite 有几个现实优势：

- 零部署成本，适合本机运行
- 便于和当前文件工作区模型共存
- 很适合单机、单服务或轻量多进程场景
- 调试简单，数据库文件可以直接跟 case/workspace 一起查看和备份

它的边界也要明确：

- 不适合高并发写入
- 不适合多节点共享写
- 不适合作为最终的大规模中心化状态库

因此建议的路线是：

**先用 SQLite 把服务化流程跑顺，再在需要时迁移到 PostgreSQL。**

---

## 3. 推荐数据库文件位置

建议在 `runtime-platform/` 下增加统一的数据目录，例如：

- `runtime-platform/data/runtime.db`

如果后续按环境区分，也可以采用：

- `runtime-platform/data/dev/runtime.db`
- `runtime-platform/data/test/runtime.db`

数据库文件应视为“状态库”，不建议和大型工件放在同一个目录层级里。

---

## 4. 表设计原则

当前阶段建议遵循以下原则：

- 核心状态使用强类型字段
- 复杂动态对象先存 JSON 文本
- 工件正文不进数据库，只存索引
- 保留足够的审计信息
- 尽量避免一开始就拆太细的关系表

SQLite 没有 PostgreSQL 的 `jsonb`，所以这里建议统一使用 `TEXT` 存 JSON 字符串，并在应用层负责序列化和校验。

---

## 5. 核心表清单

建议先落这 7 张表：

- `cases`
- `runs`
- `deployment_contexts`
- `validation_results`
- `artifacts`
- `state_transitions`
- `tool_invocations`

这已经足以支撑一版服务化 runtime。

---

## 6. 建表草案

### 6.1 `cases`

```sql
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    case_code TEXT NOT NULL UNIQUE,
    source_project_path TEXT NOT NULL,
    vuln_doc_ref TEXT,
    state TEXT NOT NULL,
    verdict TEXT NOT NULL DEFAULT 'unknown',
    boundary_type TEXT,
    validation_mode TEXT,
    safety_level TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    escalation_level TEXT,
    current_run_id TEXT,
    notes_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

说明：

- `id` 建议使用 UUID 或稳定字符串 ID
- `case_code` 用于人工可读标识，例如 `CASE-2026-0001`
- `notes_json` 先保持数组结构，避免过早拆表

### 6.2 `runs`

```sql
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    phase TEXT NOT NULL,
    task_type TEXT NOT NULL,
    status TEXT NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    failure_reason TEXT,
    suggested_next_action TEXT,
    escalation_level TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id)
);
```

说明：

- `phase` 先固定为 `deploy` / `validate`
- `status` 可对应当前 `pending`、`waiting_for_agent`、`consumed`、`failed` 等运行态

### 6.3 `deployment_contexts`

```sql
CREATE TABLE IF NOT EXISTS deployment_contexts (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    project_root TEXT NOT NULL,
    runtime_stack_json TEXT NOT NULL DEFAULT '{}',
    deployment_json TEXT NOT NULL DEFAULT '{}',
    dependencies_json TEXT NOT NULL DEFAULT '{}',
    auth_json TEXT NOT NULL DEFAULT '{}',
    verification_ready_json TEXT NOT NULL DEFAULT '{}',
    artifacts_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id),
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
```

说明：

- 这是 deploy 到 validate 的关键桥接表
- 当前阶段不建议把这些 JSON 立即拆散

### 6.4 `validation_results`

```sql
CREATE TABLE IF NOT EXISTS validation_results (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    status TEXT NOT NULL,
    verdict TEXT,
    confidence REAL,
    summary TEXT NOT NULL,
    findings_json TEXT NOT NULL DEFAULT '[]',
    evidence_json TEXT NOT NULL DEFAULT '[]',
    suggested_next_action TEXT NOT NULL,
    failure_reason TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id),
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
```

说明：

- `confidence` 使用 `REAL`
- `findings_json` 和 `evidence_json` 与现有 `result.json` 结构对齐

### 6.5 `artifacts`

```sql
CREATE TABLE IF NOT EXISTS artifacts (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    run_id TEXT,
    artifact_type TEXT NOT NULL,
    storage_type TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    file_name TEXT NOT NULL,
    mime_type TEXT,
    size_bytes INTEGER,
    hash TEXT,
    description TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id),
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
```

说明：

- `storage_type` 可先约定为 `local_fs`
- 后续迁移到对象存储时，可以扩展成 `minio` / `s3`

### 6.6 `state_transitions`

```sql
CREATE TABLE IF NOT EXISTS state_transitions (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT NOT NULL,
    reason TEXT,
    trigger_source TEXT NOT NULL,
    trigger_ref TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id)
);
```

说明：

- 这张表非常重要，后面排障和审计价值很高

### 6.7 `tool_invocations`

```sql
CREATE TABLE IF NOT EXISTS tool_invocations (
    id TEXT PRIMARY KEY,
    case_id TEXT,
    run_id TEXT,
    tool_name TEXT NOT NULL,
    request_payload_json TEXT NOT NULL DEFAULT '{}',
    response_summary TEXT,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    CHECK (case_id IS NOT NULL OR run_id IS NOT NULL),
    FOREIGN KEY (case_id) REFERENCES cases(id),
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
```

说明：

- 用于记录 MCP / service / tool 调用审计
- `response_summary` 不建议直接存特别大的原始输出

---

## 7. 推荐索引

SQLite 也应该加必要索引，否则后面查询会很快变慢。

```sql
CREATE INDEX IF NOT EXISTS idx_runs_case_id ON runs(case_id);
CREATE INDEX IF NOT EXISTS idx_runs_phase_status ON runs(phase, status);
CREATE INDEX IF NOT EXISTS idx_deployment_contexts_case_id ON deployment_contexts(case_id);
CREATE INDEX IF NOT EXISTS idx_deployment_contexts_run_id ON deployment_contexts(run_id);
CREATE INDEX IF NOT EXISTS idx_validation_results_case_id ON validation_results(case_id);
CREATE INDEX IF NOT EXISTS idx_validation_results_run_id ON validation_results(run_id);
CREATE INDEX IF NOT EXISTS idx_artifacts_case_id ON artifacts(case_id);
CREATE INDEX IF NOT EXISTS idx_state_transitions_case_id ON state_transitions(case_id);
CREATE INDEX IF NOT EXISTS idx_tool_invocations_case_run ON tool_invocations(case_id, run_id);
```

---

## 8. 与现有文件模型的映射关系

建议按下面方式做映射：

- `context/case.json` -> `cases`
- `context/run.json` -> `runs`
- `context/deployment_context.yaml` -> `deployment_contexts`
- `results/result.json` -> `validation_results`
- `evidence/*` -> `artifacts` + 文件系统

也就是说：

- 文件继续保留为快照和工件
- 数据库成为主状态源

---

## 9. 推荐的应用层服务

如果后续开始写服务代码，建议最少抽出以下访问层：

- `CaseRepository`
- `RunRepository`
- `DeploymentContextRepository`
- `ValidationResultRepository`
- `ArtifactRepository`
- `StateTransitionRepository`

这里不建议单独引入 `OrchestratorRepository`。  
`orchestrator` 更适合作为编排层，直接组合上述 repository 完成状态推进，而不是拥有独立表结构。

在 SQLite 阶段，这些 repository 可以非常轻量，甚至直接基于标准库 `sqlite3`。

---

## 10. SQLite 阶段的工程建议

### 10.1 打开外键约束

SQLite 默认外键约束可能未开启，服务启动时建议执行：

```sql
PRAGMA foreign_keys = ON;
```

### 10.2 使用 WAL 模式

为了让读写更稳定，建议启用：

```sql
PRAGMA journal_mode = WAL;
```

### 10.3 时间统一为 ISO 8601 字符串

建议继续沿用当前项目里的 ISO 时间字符串，方便和现有 JSON / schema 保持一致。

### 10.4 JSON 在应用层校验

SQLite 不负责强校验 JSON 结构，所以建议：

- 写入前走 contract/schema 校验
- 读出后统一反序列化为模型对象

---

## 11. 何时考虑从 SQLite 迁到 PostgreSQL

当出现以下情况时，可以考虑迁移：

- 多个服务实例需要共享写状态
- 并发 case 数量明显上升
- 需要更复杂的查询、过滤、统计
- 需要更严格的事务和锁语义
- 需要多用户、多团队协作

在那之前，SQLite 通常足够支撑你们当前这类本机部署与验证场景。

---

## 12. 总结

对 `runtime-platform` 当前阶段，SQLite 是一个合理的第一步：

- 成本低
- 足够稳
- 便于与现有文件驱动模型共存
- 可以快速验证服务化设计是否成立

推荐长期路线是：

**先用 SQLite 跑通服务化闭环，再按并发和协作需求决定是否迁移到 PostgreSQL。**

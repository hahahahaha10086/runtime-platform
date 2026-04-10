# Migration Map

## 目的

这份文档说明旧的 deploy / validate 知识资产，如何映射到新的 runtime-platform 布局中。

目标不是立刻删除旧目录，而是把以下几类职责拆开：

- 知识资产
- playbooks
- contracts
- orchestrator 职责

## 顶层映射

| 旧位置 | 新的 Runtime 位置 | 职责 |
| --- | --- | --- |
| `deploy_auto_skills/` | `runtime-platform/skills/deploy/` 与 `runtime-platform/playbooks/deploy/` | deploy 侧知识入口与策略拆分 |
| `vuln-validation-model/` | `runtime-platform/skills/validate/` 与 `runtime-platform/playbooks/validate/` | validate 侧知识入口与策略拆分 |
| `registry/` 或 `references/integration/` 中的旧契约说明 | `runtime-platform/contracts/` 与 `runtime-platform/docs/` | runtime 契约与 orchestrator 协议 |
| 旧 workspace 模板 | `runtime-platform/workspace-template/` | runtime workspace 启动模板 |

## Deploy 映射

### 旧 deploy 入口到新 deploy 入口

| 旧位置 | 新位置 |
| --- | --- |
| `deploy_auto_skills/README.md` | `runtime-platform/skills/deploy/deploy-skill.md` |
| `deploy_auto_skills/playbooks/deployment-decision/SKILL.md` | `runtime-platform/playbooks/deploy/deployment-decision.md` |
| `deploy_auto_skills/playbooks/failure-correction/SKILL.md` | `runtime-platform/playbooks/deploy/failure-correction.md` |
| `deploy_auto_skills/playbooks/project-understanding/SKILL.md` | `runtime-platform/skills/deploy/deploy-skill.md` |

### 旧 deploy foundations 到新 capability 索引

| 旧位置 | 新的 Runtime 归宿 |
| --- | --- |
| `foundations/artifact/*` | `runtime-platform/skills/deploy/deploy-skill.md` 中的 deploy capability 索引 |
| `foundations/architecture/*` | `runtime-platform/skills/deploy/deploy-skill.md` 中的 deploy capability 索引 |
| `foundations/entrypoint/*` | `runtime-platform/skills/deploy/deploy-skill.md` 中的 deploy capability 索引 |
| `foundations/environment/*` | `runtime-platform/skills/deploy/deploy-skill.md` 中的 deploy capability 索引 |
| `foundations/build/*` | `runtime-platform/skills/deploy/deploy-skill.md` 中的 deploy capability 索引 |
| `foundations/guard/*` | `runtime-platform/skills/deploy/deploy-skill.md` 中的 deploy capability 索引 |
| `foundations/env-probe/` | 保留为探测资产库；orchestrator 可以调用或打包其输出 |

### 旧 deploy registry 文档到新 runtime docs / contracts

| 旧位置 | 新位置 |
| --- | --- |
| `registry/runtime-contract.md` | `runtime-platform/docs/runtime-orchestrator.md` 与 `runtime-platform/contracts/` |
| `registry/deployment-context-contract.md` | `runtime-platform/contracts/deployment-context.schema.json` |
| `registry/probe-contract.md` | 后续会在 `runtime-platform/contracts/` 下继续建设 probe contract |
| `registry/catalog.md` 与加载说明 | `runtime-platform/skills/README.md` 以及 deploy skill 入口文档 |

## Validate 映射

### 旧 validate 入口到新 validate 入口

| 旧位置 | 新位置 |
| --- | --- |
| `vuln-validation-model/SKILL.md` | `runtime-platform/skills/validate/validate-skill.md` |
| `references/workflow/verification-routing.md` | `runtime-platform/playbooks/validate/verification-routing.md` |
| 面向 whitebox 推理的 workflow 指导 | `runtime-platform/playbooks/validate/whitebox-analysis.md` |

### 旧 validate 核心文档到新 runtime 角色

| 旧位置 | 新的 Runtime 归宿 |
| --- | --- |
| `references/core/verification-model.md` | validate skill 原则与 verdict 纪律 |
| `references/core/case-model.md` | `runtime-platform/contracts/case.schema.json` 加 validate case normalization |
| `references/core/access-and-value.md` | validate skill 中的 evidence / access / value 指导 |

### 旧 validate workflow 文档到新 playbooks / orchestrator 拆分

| 旧位置 | 新的 Runtime 归宿 |
| --- | --- |
| `references/workflow/verification-routing.md` | `runtime-platform/playbooks/validate/verification-routing.md` |
| `references/workflow/retry-strategy.md` | 保留为推理资产；重试计数与阈值迁移给 orchestrator |
| `references/workflow/human-decision-boundary.md` | 保留为 review policy 输入；实际 stop rules 迁移给 orchestrator |
| `references/workflow/proof-package.md` | 保留为 evidence / reporting 资产 |

### 旧 validate integration 与模板文档

| 旧位置 | 新位置 |
| --- | --- |
| `references/integration/bridge-contract.md` | `runtime-platform/docs/runtime-orchestrator.md` 与 `runtime-platform/contracts/` |
| `references/integration/deployment-context-template.yaml` | `runtime-platform/contracts/deployment-context.schema.json` 与 workspace template |
| `assets/workspace-template/` | `runtime-platform/workspace-template/` |

## 职责拆分

### 保留在旧知识资产中的内容

- 深层参考材料
- 历史 workflow 文档
- 模板
- 生态专项指导
- 示例 case 与 examples

### 迁移到 runtime-platform 的内容

- 当前 runtime 入口 skills
- 当前 playbooks
- contract 定义
- Python orchestrator
- 当前 workspace 约定

## 当前状态

迁移是刻意采用渐进式推进的：

1. 新的 runtime-platform 现在已经是活跃的 runtime 层；
2. 旧目录仍可作为知识库继续使用；
3. 旧入口文档已经指向新的 runtime 入口；
4. 后续可以继续逐项整合更深层的资产，而不会破坏当前使用方式。

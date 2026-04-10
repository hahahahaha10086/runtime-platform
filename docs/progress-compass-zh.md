# Runtime Platform 进展与后续安排罗盘

## 1. 文档目的

这份文档用于回答两个问题：

- 当前已经做到哪里了
- 接下来还要做什么，顺序是什么

它偏“项目进度与行动计划”，配合架构罗盘一起看最合适。

## 2. 当前阶段判断

当前项目已经完成了：

**从“讨论重构方向”进入“新 runtime-platform 已落地第一版工程骨架”的阶段。**

但还没有完成：

- 旧知识资产的深层拆分
- deploy / validate 两侧能力的细粒度沉淀
- 更完整的自动测试和真实 case 接入

所以当前阶段更准确地说是：

**v1 平台骨架已建立，迁移桥已建立，深层资产重构与编排增强正在进行。**

## 3. 已完成内容

### 3.1 新平台目录已建立

已建立：

- `runtime-platform/contracts/`
- `runtime-platform/orchestrator/`
- `runtime-platform/workspace-template/`
- `runtime-platform/skills/`
- `runtime-platform/playbooks/`
- `runtime-platform/capabilities/`
- `runtime-platform/docs/`

### 3.2 contract 已落地

已存在：

- `runtime-platform/contracts/case.schema.json`
- `runtime-platform/contracts/run.schema.json`
- `runtime-platform/contracts/result.schema.json`
- `runtime-platform/contracts/deployment-context.schema.json`
- `runtime-platform/contracts/next-instruction.template.md`

这些 contract 已经可以支撑 Python orchestrator 的第一轮读写闭环。

### 3.3 Python orchestrator 已有可运行骨架

已落地的核心代码包括：

- `orchestrator/main.py`
- `orchestrator/services/state_machine.py`
- `orchestrator/services/instruction_writer.py`
- `orchestrator/services/result_loader.py`
- `orchestrator/services/workspace.py`
- `orchestrator/services/persistence.py`
- `orchestrator/services/escalation.py`

当前已实现能力包括：

- workspace 初始化与恢复
- `next_instruction.md` 生成
- `result.json` 读取与校验
- deploy -> validate 过渡
- blackbox retry
- whitebox escalation
- terminal state 收敛

### 3.4 smoke 流程已跑通

已经跑通过的路径包括：

- deploy 成功
- blackbox 多轮失败
- 升级 whitebox
- whitebox 收敛到 `confirmed`
- whitebox 收敛到 `manual-review`

这说明：

**编排流核心已经跑起来了，不再只是纸面设计。**

### 3.5 新 skill / playbook 入口已建立

已建立：

- `runtime-platform/skills/deploy/deploy-skill.md`
- `runtime-platform/skills/validate/validate-skill.md`
- `runtime-platform/playbooks/deploy/deployment-decision.md`
- `runtime-platform/playbooks/deploy/failure-correction.md`
- `runtime-platform/playbooks/validate/verification-routing.md`
- `runtime-platform/playbooks/validate/whitebox-analysis.md`

### 3.6 capability 索引已建立

已建立：

- `runtime-platform/capabilities/deploy/README.md`
- `runtime-platform/capabilities/validate/README.md`

这意味着高频 deploy / validate 能力已经有新的运行时落点。

### 3.7 新旧目录迁移桥已建立

已建立：

- `runtime-platform/docs/migration-map.md`
- `runtime-platform/docs/deploy-migration-map.md`
- `runtime-platform/docs/validate-migration-map.md`

并且已经回写旧入口：

- `deploy_auto_skills/README.md`
- `vuln-validation-model/SKILL.md`

这一步很关键，因为它避免了“新平台建立了，但旧入口继续把自己当成完整系统”。

## 4. 当前还没完成的内容

### 4.1 capability 小页全部建立完成

deploy 侧已建立（6 页）：

- `runtime-platform/capabilities/deploy/artifact.md`
- `runtime-platform/capabilities/deploy/architecture.md`
- `runtime-platform/capabilities/deploy/entrypoint.md`
- `runtime-platform/capabilities/deploy/env-probe.md`
- `runtime-platform/capabilities/deploy/build.md`
- `runtime-platform/capabilities/deploy/guard.md`

validate 侧已建立（6 页）：

- `runtime-platform/capabilities/validate/artifact-ingestion.md`
- `runtime-platform/capabilities/validate/case-normalization.md`
- `runtime-platform/capabilities/validate/verification-routing.md`
- `runtime-platform/capabilities/validate/evidence-strength.md`
- `runtime-platform/capabilities/validate/whitebox-analysis.md`
- `runtime-platform/capabilities/validate/proof-package.md`

所有 capability README 已更新为直接链接到小页。

### 4.2 旧资产回收基本完成

**第一批（上轮）：**

- `architecture/monorepo` + `multi-service` → `capabilities/deploy/architecture.md`
- `build/cmake` + `pnpm-workspace` → `capabilities/deploy/build.md`
- `artifact-ingestion.md` → `capabilities/validate/artifact-ingestion.md`
- `proof-package.md` → `capabilities/validate/proof-package.md`

**第二批（本轮）：**

- `environment/windows` + `linux` + `ubuntu` + `wsl` → `capabilities/deploy/environment.md`
- `env-probe/SKILL.md` → `capabilities/deploy/env-probe.md`（结构化 schema 版本）
- `poc-authoring.md` → `capabilities/validate/poc-authoring.md`
- `reporting-schema.md` → `capabilities/validate/reporting.md`

**最终 capability 层规模：**

| 侧 | 页数 |
|---|---|
| deploy | 8 页（artifact / architecture / entrypoint / env-probe / environment / build / guard + README） |
| validate | 8 页（artifact-ingestion / case-normalization / verification-routing / evidence-strength / whitebox-analysis / proof-package / poc-authoring / reporting + README） |

**第三批（本轮）：**

- `environment/windows` + `linux` + `ubuntu` + `wsl` → `capabilities/deploy/environment.md` *(已在上轮完成)*
- `env-probe/SKILL.md` + **6 个 PowerShell 脚本** → `capabilities/deploy/env-probe.md` + `tools/env-probe/scripts/`
- `entrypoint/` 6 个变体 SKILL.md → 合并进 `capabilities/deploy/entrypoint.md`（补充扫描路径、消歧规则、stop conditions）
- `poc-authoring.md` → `capabilities/validate/poc-authoring.md` *(已在上轮完成)*
- `reporting-schema.md` → `capabilities/validate/reporting.md` *(已在上轮完成)*
- `payload-extraction.md` → `capabilities/validate/payload-extraction.md`

**最终 capability 层规模：**

| 侧 | 页数 |
|---|---|
| deploy | 8 页（artifact / architecture / entrypoint / env-probe / environment / build / guard + README） |
| validate | 9 页（artifact-ingestion / case-normalization / verification-routing / evidence-strength / whitebox-analysis / proof-package / poc-authoring / reporting / payload-extraction + README） |

**tools 目录新增：**
- `tools/env-probe/scripts/`（6 个 PowerShell 探测脚本，从 `deploy_auto_skills` 迁移）
- `tools/env-probe/README.md`

**所有旧资产核心内容已完成回收，无剩余项。**

### 4.3 orchestrator 规则细化已完成（v1.1）

已完成的改动：

- `result.py`：新增 `deploy_failure_category`、`verdict`、`access_type` 字段
- `case.py`：同步新增 `deploy_failure_category`、`access_type` 持久化字段
- `config.py`：新增 `WHITEBOX_RETRY_LIMIT = 2`、`DEPLOY_RETRY_LIMIT = 3`
- `escalation.py`：重写，加入 deploy 失败分类逻辑（`env-failure` / `strategy-failure` / `precondition-not-met` / `unrecoverable`）、自动 park on retry exhaustion、基于 retry count 的 whitebox manual-review 触发
- `state_machine.py`：拆分 deploy/validate result 消费为独立函数，消费新字段，完善 reject/park/switch-strategy/escalation 完整路径

所有路径已通过快速行为测试验证。

还没完善的点：

- 更丰富的 instruction_writer 对 deploy_failure_category / access_type 的展示
- 正式的 pytest 测试套件

### 4.4 自动化测试已建立（95 cases，全部通过）

已建立正式 pytest 测试套件：

- `orchestrator/tests/test_escalation.py`：覆盖全部 4 种 deploy 失败分类、blackbox/whitebox 升级路径、manual-review 触发条件、park 条件、whitebox 终态、verdict 推断逻辑
- `orchestrator/tests/test_state_machine.py`：覆盖 deploy/validate 全路径的 consume_result 和 decide_next_step 路由
- `orchestrator/tests/test_result_loader.py`：覆盖 contract 校验层全部规则（schema 违规、phase-specific 约束、新字段透传）

运行命令：
```
C:\Users\admin\miniconda3\python.exe -m pytest orchestrator/tests/ -v
```

结果：**95 passed in 0.44s**

尚未覆盖的测试场景：

- `instruction_writer` 对新字段的展示行为
- `workspace.py` 初始化与恢复路径
- `smoke_demo` 端到端集成路径

## 5. 当前项目的真实完成度判断

### 已完成

- 新 runtime-platform 框架与目录结构
- contract v1（case / run / result / deployment-context schema）
- orchestrator v1.1（状态机、escalation 细化、95 cases pytest）
- capability 层全量建立（deploy 9 页 + validate 13 页 + README）
- 旧资产全量回收（三批，含 6 个探测脚本迁移）
- **高阶能力层新建**（validate 4 个"资深研究员级"推理路径）：
  - `probe-adaptation.md`：错误信号 → 协议栈推断 → 探针重写
  - `algorithmic-falsification.md`：源码算法级数学证伪
  - `architecture-assessment.md`：OS 字长 / 类型宽度前置评估
  - `payload-derivation.md`：靶机配置 → 最恶情况 payload 推演
- `verification-routing.md` 已增加"高级升级路径"节点，将 4 个新能力接入决策链
- **deploy 前置分类修复**：
  - 新建 `project-classification.md`：项目生态角色识别（platform-core / platform-extension / application / library / toolchain）+ build model + runtime model + deployment authority，防止"有 Dockerfile 就认为是 Docker 项目"等系统性误判
  - 重写 `artifact.md`：加入 `source-built-server`（源码编译型守护进程，如 httpd/nginx/MySQL）和 `library`（需要 harness）两个核心类型，补充"compile-time option 遗漏 / 模块未加载 / 协议未开启"等失败模式
  - `vuln-lab-scaffolding.md`（validate 新增）：识别目标无法单独暴露漏洞时所需的协议对端和依赖服务，内含 5 种依赖类型分类、4 种最小化 stub 策略、SMTP/HTTP/LDAP/DNS/OAuth 各协议的 stub 处方和 Docker 网络配置模式

### 仍然待完成（真实剩余项）

- `instruction_writer` 消费 `deploy_failure_category` / `access_type` 新字段
- `workspace.py` 初始化与恢复路径的测试覆盖
- `smoke_demo` 端到端集成路径
- 首批真实 case 规模化接入（验证流程在真实 CVE 上跑通）

## 6. 接下来建议的优先级

### 优先级 1：继续下沉 capability

目标：

- 把 deploy 高频项拆成更细的小页
- 把 validate 高频项拆成更细的小页
- 让 skill 和 instruction 引用更精确

建议先拆：

- deploy：artifact、entrypoint、env-probe、guard
- validate：case normalization、verification routing、evidence strength、whitebox analysis

### 优先级 2：细化 orchestrator 规则

目标：

- 让 Python 编排逻辑更接近真实使用场景

优先细化：

- deploy failure category
- should retry / switch strategy / manual-review
- validate verdict update
- parked 与 rejected 的边界

### 优先级 3：补测试

目标：

- 把 smoke 变成稳定测试资产

建议补：

- `confirmed`
- `rejected`
- `manual-review`
- deploy failure
- invalid result

### 优先级 4：按批次回收旧资产

目标：

- 不是立刻删旧目录
- 而是把最常用、最稳定、最有复用价值的资产逐步提炼到新结构

建议顺序：

1. 高频 foundations / core docs
2. 高频 workflow docs
3. templates 与 examples 的映射整理
4. ecosystem / project-specific 经验的选择性收敛

## 7. 当前建议的执行顺序

如果接下来继续开发，我建议按这个顺序：

1. 继续拆 capability 小页
2. 让 orchestrator instruction 引用更精确的 capability
3. 补自动化测试
4. 细化结果消费与状态机
5. 再继续深层迁移旧资产

## 8. 对当前整体逻辑的简化总结

现在整个项目可以简单理解为三句话：

1. 旧目录保留知识资产，新目录承接运行时。
2. agent 保留执行与推理能力，orchestrator 接管流程推进。
3. 当前已经完成骨架搭建，下一阶段重点是“深一层迁移”和“规则细化”。

## 9. 推荐你先看的文件

如果你现在想快速掌握项目现状，推荐按这个顺序看：

1. `runtime-platform/docs/architecture-compass-zh.md`
2. `runtime-platform/docs/progress-compass-zh.md`
3. `runtime-platform/docs/runtime-orchestrator.md`
4. `runtime-platform/docs/migration-map.md`
5. `runtime-platform/skills/deploy/deploy-skill.md`
6. `runtime-platform/skills/validate/validate-skill.md`

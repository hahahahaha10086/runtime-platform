# Skill Boundaries v1

## 目的

这份文档解释在 runtime-platform 拆分之后，哪些内容仍应保留在 skills 与 playbooks 中，哪些内容不再属于它们。

## 保留在 Skills 中

Skills 与 capability 引用应保留：

- 原子领域知识
- 局部决策启发式
- 证据解释指导
- 安全执行规则
- 当前轮次的聚焦阅读顺序

## 保留在 Playbooks 中

Playbooks 应保留：

- 策略偏好
- 路径比较逻辑
- 失败解释指导
- whitebox 分析偏好

Playbook 不应该拥有状态迁移逻辑。

## 移交给 Orchestrator

下面这些内容现在属于 orchestrator 职责：

- case 状态迁移
- 重试计数器
- 升级阈值
- 终态决策
- 下一轮生成
- 结果消费规则

## Deploy 拆分

- 旧 deploy foundations 与 ecosystems 仍作为知识资产保留在 `deploy_auto_skills/`
- 当前 runtime 入口是 `runtime-platform/skills/deploy/deploy-skill.md`
- 当前 deploy playbooks 位于 `runtime-platform/playbooks/deploy/`

## Validate 拆分

- 旧 validate references 与 templates 仍作为知识资产保留在 `vuln-validation-model/`
- 当前 runtime 入口是 `runtime-platform/skills/validate/validate-skill.md`
- 当前 validate playbooks 位于 `runtime-platform/playbooks/validate/`

## 实用规则

编辑内容时可以用这个判断：

- 如果它回答的是“这一轮应该怎样做好”，那它属于 skills 或 playbooks
- 如果它回答的是“下一轮是什么，为什么”，那它属于 orchestrator

# Validate Migration Map

## 范围

这份文档把 `vuln-validation-model/` 下旧的 validate 侧材料映射到新的 runtime-platform 布局中。

它只是迁移说明，不替代旧内容，也不引入新的状态机逻辑。

## 主要落点

- `runtime-platform/capabilities/validate/README.md` 是高频 validate 知识的 capability 落地索引。
- `runtime-platform/skills/validate/validate-skill.md` 是新的 validate 侧入口。
- `runtime-platform/playbooks/validate/verification-routing.md` 是路径选择 playbook。
- `runtime-platform/playbooks/validate/whitebox-analysis.md` 是 whitebox 机制分析 playbook。

## 精确映射

| 旧来源 | 新落点 | 说明 |
| --- | --- | --- |
| `vuln-validation-model/SKILL.md` | `runtime-platform/skills/validate/validate-skill.md` | 旧 validate 入口行为现在拆成一个轻量入口 skill 加若干 playbooks。 |
| `references/core/verification-model.md` | `runtime-platform/skills/validate/validate-skill.md` | 核心验证模型、verdict 纪律、boundary types、安全等级、证据措辞。 |
| `references/core/case-model.md` | `runtime-platform/capabilities/validate/README.md` | case normalization 现在被呈现为 capability 区域，由 `validate-skill.md` 暴露，结构形状由 `case.schema.json` 承载。 |
| `references/core/verification-model.md` | `runtime-platform/playbooks/validate/verification-routing.md` | 路径选择、路径顺序以及 boundary-first 决策流。 |
| `references/core/verification-model.md` | `runtime-platform/playbooks/validate/whitebox-analysis.md` | 面向 whitebox 的机制分析与证据质量判断。 |
| `references/core/access-and-value.md` | `runtime-platform/skills/validate/validate-skill.md` | access scope、principal 与 value judgment 现在作为 validate capability 存在，不再是独立 playbook。 |
| `references/workflow/verification-routing.md` | `runtime-platform/playbooks/validate/verification-routing.md` | 直接迁移路由逻辑。 |
| `references/workflow/retry-strategy.md` | `runtime-platform/playbooks/validate/whitebox-analysis.md` | 只有 whitebox 分析相关部分落在这里。retry counters 与 escalation thresholds 归 orchestrator，不归 skill / playbook。 |

## Capability 索引放置

下面这些旧思路，现在以 validate capability 的形式存在于 `runtime-platform/skills/validate/validate-skill.md` 中：

- `case.normalization`
- `boundary.classification`
- `precondition.analysis`
- `signal.definition`
- `route.blackbox`
- `route.whitebox`
- `payload.narrowing`
- `analysis.interceptor-location`
- `analysis.rejection-reasoning`
- `verdict.evidence-strength`
- `verdict.access-and-value`

相同的 capability 区域，也被整理为 runtime 可复用的结构，放在：

- `runtime-platform/capabilities/validate/README.md`

## Playbook 放置

下面这些旧 workflow 思路，现在用 playbook 表达：

- 路径选择与升级直觉 -> `runtime-platform/playbooks/validate/verification-routing.md`
- whitebox 跟踪与机制解释 -> `runtime-platform/playbooks/validate/whitebox-analysis.md`

## 不迁入 Validate Skill / Playbooks 的内容

这些旧参考仍然重要，但它们不应该放进 validate skill 或 validate playbooks：

- `references/workflow/human-decision-boundary.md` -> orchestrator 与人工评审策略
- `references/workflow/proof-package.md` -> 证据打包与提交流程
- `references/workflow/reporting-schema.md` -> 报告与交付 schema
- `references/workflow/evidence-presentation.md` -> 证据打包与面向 reviewer 的摘要
- `references/workflow/mitigation-authoring.md` -> 修复建议撰写
- `references/workflow/payload-extraction.md` -> payload 推导，通常位于 validation 下游

## 使用规则

迁移或编辑 validate 侧材料时，请保持下面这个拆分：

- capability index = agent 能做的原子动作
- playbooks = 路径选择与 whitebox 分析偏好
- orchestrator = 重试计数、升级阈值、终态决策

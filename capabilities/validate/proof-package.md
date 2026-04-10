# Capability: proof-package

## 目的

当一个 case 达到 `verdict = confirmed`，或被明确要求进入提交阶段时，整理一份标准化 proof package，供审阅者或开发者直接阅读。本能力规定“什么时候产出”和“怎么产出”这份材料。

proof package 不是研究日志，而是让另一个人可以接手和行动的最小必需材料集。

## 触发条件

满足以下任一条件时进入本能力：

- `verdict = confirmed`
- 用户要求 submission、filing、reporting 或正式 handoff
- case 属于 `high-priority`，且证据收集已完成
- case 需要从内部验证流转到外部审阅

## 什么时候不要进入

以下情况不要产出 proof package：

- `verdict = inconclusive`
- `state = parked`
- 主要阻塞还在 environment、PoC 或 observation
- 最小 payload 尚未识别
- 关键证据还无法提炼成审阅友好的摘录

## 必需章节

每份 proof package 都必须包含：

| Section | Content |
|---|---|
| Vulnerability title | 面向审阅者的简短标题 |
| Affected component and version | 具体库、模块、版本范围 |
| Preconditions | claim 依赖的所有已确认条件 |
| Summary | 2-3 句话概述漏洞与影响 |
| Minimal payload | 最小可工作的触发输入，原样给出 |
| Reproduction steps | 来自真实成功运行的、可直接复制执行的命令序列 |
| Key evidence excerpt | 能直接证明 claim 的关键日志、输出或工件片段 |
| Actual impact | 实际达成的影响：`<access_type> @ <scope> as <principal>` |
| Fix and mitigation | 与根因绑定的具体修复建议 |

## 编写规则

- 为审阅者写，不是为研究者自己写
- 提炼最小证据，不要贴原始日志大段转储
- 不要堆砌大段业务逻辑或生态背景
- 不要在 package 文案里把 `likely` 升级成 `confirmed`
- 缓解建议必须对应真实根因，不能只写泛泛的“升级库版本”

## 阻塞条件

如果满足以下任一条件，应标记 package blocked，暂不生成：

- 最小 payload 仍未知
- 关键证据无法压缩成可读摘录
- Verdict 仍不稳定
- Access scope 仍有未解决歧义
- Mitigation 对应不上已观测到的根因

## 输出文件

必选：

- `summaries/<case-id>-Proof-Package.md`

按需要可选：

- `summaries/<case-id>-Payload-Only.md`：当 payload 本身就是主要交付物
- `summaries/<case-id>-Evidence-Pack.md`：当需要更详细的日志证据包
- `summaries/<case-id>-Mitigation-Note.md`：单独的修复建议说明
- `summaries/<case-id>-Report-Draft.md`：可直接提交的报告草稿

在宣布 case 完成前，至少要先产出主 proof package。

## Package Ready 跟踪

在 `case.json` 中记录：

```json
{
  "proof_package": {
    "package_ready": true,
    "minimal_payload_ready": true,
    "evidence_excerpt_ready": true,
    "mitigation_ready": true,
    "report_draft_ready": false,
    "output_paths": ["summaries/CASE-0001-Proof-Package.md"],
    "package_blocking_reason": ""
  }
}
```

## 相关能力

- `evidence-strength.md`：在进入本能力前决定 verdict
- `case-normalization.md`：决定 proof package 应反映的 claim 结构

Legacy source: `vuln-validation-model/references/workflow/proof-package.md`

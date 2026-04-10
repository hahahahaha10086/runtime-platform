# Capability: reporting

## 目的

当一个 case 已具备完整 proof package 后，产出正式报告草稿。本能力规定面向外部提交的漏洞报告，其结构、内容规则和语言约束。

report draft 与 proof package 不同：

- **Proof Package**：内部证据整理与技术证明，用于审阅和交接
- **Report Draft**：面向外部提交或正式披露的审阅友好文档

## 触发条件

在以下情况进入本能力：

- `proof_package.package_ready = true`
- 用户要求正式提交，例如 CVE、CNVD 或内部披露
- `verdict = confirmed` 且 case 已准备好进入外部审阅
- 一个 `rejected` case 仍有审阅价值，需要进入 defense-succeeded 附录

## 什么时候不要进入

以下情况不要生成报告：

- `verdict = inconclusive`
- `proof_package.package_ready = false`
- 最小 payload 仍不稳定
- 关键证据摘录不清晰
- 影响结论仍依赖尚未解决的假设

## 产出顺序

始终遵循这个顺序，不要跳步：

1. 完成技术验证
2. 产出 Proof Package（`proof-package.md`）
3. 产出 Report Draft（当前能力）
4. 如果是多 case，再产出 Submission Portfolio

## 必需章节

| # | Section | Must contain |
|---|---|---|
| 1 | Vulnerability title | 简短、准确、不耸动 |
| 2 | Baseline info | 受影响组件、已验证版本范围、漏洞类型、测试环境 |
| 3 | Conclusion summary | 确认了什么、在什么条件下确认、哪些点未确认 |
| 4 | Affected scope | 已确认版本、疑似版本、未验证版本，必须分开写 |
| 5 | Trigger preconditions | claim 依赖的全部已确认前置条件 |
| 6 | Minimal payload | 最小可工作触发输入，原样给出，不带 PoC 壳子 |
| 7 | Reviewer Runbook | 来自真实成功运行的可执行步骤 |
| 8 | Key evidence excerpt | 最短、且能直接证明 claim 的证据片段 |
| 9 | Confirmed impact | 使用格式：`<access_type> @ <scope> as <principal>` |
| 10 | Limits and environment boundaries | 哪些内容**没有**被确认；还需要哪些额外条件 |
| 11 | Fix and mitigation | 临时缓解 + 根因修复 |
| 12 | Appendix | 被拒绝 sibling、误报分流、扩展日志 |

## Runbook 规则

Reviewer Runbook 必须：

1. 来自一次**真实成功运行**，不是理论步骤说明
2. 给出可执行命令，而不是抽象 prose
3. 分成：prerequisite build -> compile -> run -> expected output
4. 在相关时写明 working directory
5. 标注平台差异，例如 classpath 分隔符 `:` 与 `;`、shell 与 PowerShell

不合格示例：

- “Compile PoC and observe output”
- “Execute the exploit in a test environment”
- 只有编号步骤，没有实际命令

合格示例：

```text
Compile:
  javac -encoding UTF-8 -cp "core/target/classes;extension/target/classes" PoC.java

Run:
  java -cp "pocs;core/target/classes;extension/target/classes" -Dpoc.dryrun=false PoC

Expected output:
  [SUCCESS] Bypass successful!
  [CONFIRMED] Class loading path was reached
```

## Evidence Strength 规则

报告中的证据强度必须与实际证明内容一致：

- 如果只确认了 bypass，就只写 bypass
- 如果只确认了 DoS，就不要升级成 RCE
- 如果只有 whitebox existence proof，就明确写出来
- 如果进一步影响还依赖 gadget、配置或 exploit chain，把它写进第 10 节，不要写进第 9 节

## Rejected Case 规则

三种去向：

| Category | Where it goes |
|---|---|
| `confirmed` | 正文主报告 |
| `rejected` 但有审阅价值 | 附录或 “Defense Succeeded” 章节 |
| `rejected` 且价值低 | 仅内部跟踪 |

一个被拒绝的 case 在以下情况下仍有审阅价值：

- 它证明产品在该攻击面上是安全失败的
- 它证明扫描器或上游报告夸大了影响
- 它证明某个内部防御层有效阻断了声称的利用路径

## 报告语言规则

使用证据锚定、克制的表述：

- “Confirmed” / “Observed” / “Under the following conditions”
- “May further lead to”（用于未验证升级路径）
- “This report has not verified”（用于未确认影响）

避免：

- “Critical-level” / “Zero-day” / “Nuclear”
- “Definitely exploitable” / “Absolutely”
- 任何超出已确认证据范围的措辞

## 输出文件

主要文件：

- `summaries/<case-id>-Report-Draft.md`

可选变体：

- `summaries/<case-id>-CNVD-Report-Draft.md`
- `summaries/<case-id>-CVE-Report-Draft.md`
- `summaries/Submission-Portfolio.md`（多 case 批量时）

## 相关能力

- `proof-package.md`：进入本能力前必须先完成
- `evidence-strength.md`：决定影响措辞和置信度

Legacy source: `vuln-validation-model/references/workflow/reporting-schema.md`

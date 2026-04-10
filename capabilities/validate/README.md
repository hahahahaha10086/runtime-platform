# Validate Capabilities

这个索引用来把 validate 侧 capability 区域映射到对应的 runtime capability 页面。

旧的权威知识来源仍保留在：

- `vuln-validation-model/references/core/`
- `vuln-validation-model/references/workflow/`
- `vuln-validation-model/references/integration/`

当前正在使用的 runtime 入口是：

- [validate skill](../../skills/validate/validate-skill.md)

当前正在使用的策略 playbook 是：

- [verification routing](../../playbooks/validate/verification-routing.md)
- [whitebox analysis](../../playbooks/validate/whitebox-analysis.md)

**进入验证阶段前强制执行（当 source_materials 非空时）：**

- [runbook-extraction](./runbook-extraction.md) — 剧本优先提取，必须在任何探针执行之前完成

## Capability 页面

### [runbook-extraction.md](./runbook-extraction.md) ⚡ [前置必读，当 source_materials 非空时]

在 **任何** 探针或 PoC 执行之前，从 source_materials（报告文档、PoC 说明、研究笔记）中系统性地提取可执行复现剧本。覆盖全文扫描策略、可执行单元提取优先级（完整剧本 > 代码块 > 命令片段）、环境对齐检查、执行日志与剧本差异处理。这是"剧本驱动执行"的核心能力，解决 Agent 盲目探索、忽视现成复现指引的问题。

### [classpath-recon.md](./classpath-recon.md) ⚡ [反序列化/类加载漏洞必读]

在构造任何反序列化 / Gadget 链 PoC 之前，先扫描 `pom.xml` / `build.gradle`，根据目标真实依赖选择最匹配的 Gadget 链（CC1/CC6、Spring1、Groovy1 等）。包含依赖-链映射表、阶梯式三步验证策略（防线探测 → 依赖链试探 → 命令执行，任一步成功即可 confirmed）、`bypass_signals` 填写规范。这是阶段三"依赖感知 PoC 构造"的核心能力。

### [vuln-lab-scaffolding.md](./vuln-lab-scaffolding.md)

当目标无法在孤立状态下暴露漏洞时，用来识别所需的协议对端与依赖服务。覆盖 5 类依赖类型（protocol-peer、proxy-backend、identity-provider、data-sink、infrastructure）、4 类满足策略（capture-only stub、protocol stub、minimal real instance、controlled replay），并提供 SMTP、HTTP backend、LDAP、DNS、OAuth 的最小 stub 方案。每个依赖同时也是一个观测点。

### [artifact-ingestion.md](./artifact-ingestion.md)

把原始漏洞材料（报告、PoC 文件、笔记、AI 输出）转成标准化的候选集合。覆盖材料盘点、信号质量分类、claim 提取、去重与初始 case 建立。


### [case-normalization.md](./case-normalization.md)

把原始漏洞候选转成可测试的 claim，补齐 boundary type、candidate type、precondition 列表与 success signal。任何测试开始前都必须完成这一层。

### [verification-routing.md](./verification-routing.md)

根据 boundary type 与 candidate type 选择正确的验证模式（`blackbox`、`whitebox`、`hybrid`）和安全等级（`safe-probe`、`standard-validation`、`destructive-validation`）。

### [evidence-strength.md](./evidence-strength.md)

评估已收集证据，给出 verdict（`confirmed`、`likely`、`inconclusive`、`rejected`），判断 access type 与作用范围，并打上 value label（`high-priority`、`conditional`、`low-value`）。

### [whitebox-analysis.md](./whitebox-analysis.md)

当 blackbox 不足以回答问题时：定位拦截点，分类拒绝原因（`defense-succeeded`、`precondition-not-met`、`proof-gap`），并判断这些结果对 verdict 的影响。

### [proof-package.md](./proof-package.md)

当 case 进入 `confirmed` 后，组装标准化 proof package 交给 reviewer。规定触发条件、必需章节、阻塞条件和输出文件结构。

### [poc-authoring.md](./poc-authoring.md)

编写和迭代基于证据的 PoC。覆盖 PoC 类型分类（probe / verification / exploitation）、按 boundary type 给出的指导、修订顺序规则，以及输出注释格式。

### [reporting.md](./reporting.md)

生成正式报告草稿，用于外部提交（CVE、CNVD、内部披露）。规定必需章节、Reviewer Runbook 规则、证据强度措辞限制，以及 rejected case 的处理方式。

### [payload-extraction.md](./payload-extraction.md)

从 PoC 或业务包装层中提取最小因果触发器。覆盖 payload 类型、去噪规则、提交准备标准，以及输出跟踪 schema。

---

## 高阶 Capability（高专业度升级路径）

下面这些 capability 用来填补“PoC 失败 → inconclusive”与“我们可以给出权威 verdict”之间的差距。它们把资深研究员级别的推理过程编码成结构化流程。

### [probe-adaptation.md](./probe-adaptation.md)

当 probe 失败时，用来判断失败是否来自探针本身并不适配目标协议栈。覆盖错误信号分类（broken pipe、`error reading status line`、426）、协议栈推断（h2c vs HTTP/1.1）以及带运行时选择指引的探针重写协议。

### [algorithmic-falsification.md](./algorithmic-falsification.md)

当 blackbox 失败且 whitebox 表明障碍在算法本身时，用来给出数学 / 结构性证伪。覆盖 4 种不可能性模式：常数上界、短路级联停止、复杂度不匹配、类型宽度违例。它可以把 verdict 从 `inconclusive` 提升为 `rejected`，并给出接近法庭级别的置信度。

### [architecture-assessment.md](./architecture-assessment.md)

用于溢出 / 内存 / 耗尽类 claim 的 **PoC 编写前置检查**。评估操作系统位宽、C 类型宽度（`sizeof(size_t)`）、地址空间上限、ASLR、栈保护状态。可以在浪费 PoC 周期之前，提前识别架构层面的不可能性（例如“x86_64 上的 4 GB 整数溢出”）。

### [payload-derivation.md](./payload-derivation.md)

面向 DoS / ReDoS / 资源类 claim：读取目标的真实配置，提取生效规则集，并为当前配置数学推导最坏情况 payload。覆盖 glob 回溯推导、替换累积计算、时间基线方法。报告里的通用 payload，几乎从来不是你当前目标上的最坏情况 payload。

## 使用规则

当当前轮次需要 validation 知识时，使用这个 capability 索引。
当轮次需要路由偏好或 whitebox 机制分析时，进入 validate playbooks。
如果问题是重试计数、升级阈值或终态判定，请转到 orchestrator 文档。

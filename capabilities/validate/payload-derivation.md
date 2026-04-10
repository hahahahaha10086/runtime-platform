# Capability: payload-derivation

## 核心原则

报告自带的 payload 经常只是“通用示意”，并不一定适配你眼前这个真实配置。`payload-derivation` 的目标，是基于目标当前配置、规则集和实现细节，推导出真正能打到边界的输入。

这不是“把 payload 改得更花”，而是让 payload 与目标现实对齐。

## 什么时候使用

以下情况适合进入本能力：

- 报告中的 PoC payload 没有任何可观测影响
- whitebox 显示路径可达，但现有 payload 没击中关键约束
- 目标行为强依赖 live config、header 规则、parser 细节或协议选项
- 你需要针对当前实例推导最坏情况输入，而不是沿用通用 PoC

## 四步推导框架

### Step 1: 读取真实配置

确认：

- 目标启用了哪些模块、过滤器、代理规则、解析选项
- 哪些字段会被保留、标准化、重写或丢弃
- 哪些 header、参数、对象字段会真正进入敏感路径

### Step 2: 明确关键约束

问清：

- 哪个字段真正驱动边界跨越？
- 它的允许字符、长度、结构限制是什么？
- 进入敏感点前还会经过哪些变换？

### Step 3: 构造最坏情况输入

基于约束，推导：

- 最可能到达敏感点的字段形状
- 最能放大资源消耗的输入规模
- 最能穿过 canonicalization 或 rewrite 的表达方式

### Step 4: 测量与收敛

不要一次跳到“最大 payload”。应：

- 从最小可疑输入开始
- 单维度扩大强度
- 记录每一步的响应和观测信号
- 收敛到真正的最小有效 payload

## 测量协议

每次推导迭代至少记录：

- 输入版本
- 变更点
- 目标关键配置
- 主 `success signal`
- `failure signal`
- 是否比上一个 payload 更接近边界

## 输出记录

在 `case.json` 或 round notes 中记录：

```yaml
payload_derivation:
  source_payload: "report-default-poc"
  live_constraints:
    - "backend rewrites X-Forwarded-* headers"
    - "only HTTP/2 upstream path reaches vulnerable branch"
  derivation_steps:
    - "replaced HTTP/1.1 client with native HTTP/2 client"
    - "reduced header set to conflicting forwarded metadata only"
  best_payload: "..."
  minimal_effective_payload: "..."
  notes: ""
```

## 相关能力

- `probe-adaptation.md`：如果问题先出在协议或探针层，先修 probe 再推 payload
- `vuln-lab-scaffolding.md`：某些 payload 推导依赖完整实验拓扑
- `payload-extraction.md`：当推导完成后，再把有效 payload 抽成 reviewer-friendly 版本

## 例子

### 通用 PoC 对你的代理配置无效

报告里的 payload 假设目标会原样转发一组 header，但真实配置会重写其中大部分字段。此时要基于 live config 重新推导，只保留真正能穿透 rewrite 规则的最小 header 组合。

### ReDoS payload 需要按当前规则集重算

一个公开 payload 在你的规则集上没有明显延迟，并不说明 claim 错。应读取实际正则、前置预处理和长度限制，再重新推导当前配置下的最坏输入。

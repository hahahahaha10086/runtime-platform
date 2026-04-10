# Capability: payload-extraction

## 目的

从 PoC、脚本或业务包装层中提取真正触发漏洞的最小输入。目标是隔离因果输入、去掉噪声，并产出一个审阅者一眼就能看懂的触发体。

最小 payload 不是缩短版 PoC，它是原子级触发输入。

## 触发条件

满足以下任一情况时执行 payload extraction：

- 已开始准备 proof package
- 当前 PoC 含有大量启动代码、日志代码或业务脚手架，掩盖了真实触发点
- 一个多步骤 PoC 中，尚不清楚哪部分输入才是真正的因果触发
- case 需要展示给外部审阅者

## Payload 类型

| Type | Examples |
|---|---|
| `http-request` | 完整请求：方法、路径、headers、body |
| `json` | JSON payload，可能只有一个关键字段 |
| `xml` | XML 文档、DTD 实体或 schema payload |
| `cli-input` | 带特定参数的命令行输入 |
| `header-set` | 一组关键 HTTP header |
| `regex` | 触发 ReDoS 的 pattern 字符串 |
| `binary` | 用于内存破坏或格式解析的字节序列 |
| `source-snippet` | 展示触发结构的最小 Java / Python 等代码片段 |

## 提取规则

1. 只保留在因果上必要的字段或字节
2. 显式标出关键字段或关键参数
3. 去掉不属于触发路径的启动代码
4. 如果良性 baseline 有助于对比，可以和最小 payload 一起保留
5. 在宣布完成前，必须确认抽出来的 payload 仍能触发主 `success signal`

## 去噪优先级

按这个顺序剥离：

1. Framework startup / bootstrapping code
2. 长注释块
3. 无关配置
4. 非关键辅助请求
5. 与 `success signal` 无关的额外输出

## Submission Ready 标准

一个 payload 满足以下条件时，才算可提交：

- 审阅者不用读完整 PoC 也能理解它
- 它与 claim 直接对应，一个 claim 对应一个 payload
- 它与主 `success signal` 之间有直接关系
- 它足够短，可以原样引用进 proof package

## 输出跟踪

在 `case.json` 里记录：

```json
{
  "payload_extraction": {
    "payload_type": "json",
    "raw_sources": ["vuln-validation/runs/CASE-0001/poc-001.java"],
    "minimal_payload": "{\"@type\":\"...class.name...\"}",
    "trigger_fields": ["@type"],
    "noise_removed": ["bootstrapping code", "logging wrapper"],
    "ready_for_submission": true
  }
}
```

## 相关能力

- `poc-authoring.md`：决定应该写什么类型的 PoC
- `proof-package.md`：最小 payload 是 proof package 的必需章节
- `evidence-strength.md`：只有在 verdict 至少达到 `likely` 或 `confirmed` 时，payload 才适合进入正式材料

Legacy source: `vuln-validation-model/references/workflow/payload-extraction.md`

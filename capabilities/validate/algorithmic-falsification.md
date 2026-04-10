# Capability: algorithmic-falsification

## 核心原则

有些 claim 不是“环境没配好”或“PoC 还没写对”，而是在算法、数学边界或代码结构上就不可能成立。对于这类 case，目标不是继续撞，而是给出可审计的结构化证伪。

`algorithmic-falsification` 的目标，是把“直觉上不成立”变成“有证据的 rejected”。

## 什么时候使用

在以下情况使用：

- PoC 失败，且 whitebox 显示障碍来自算法本身，而不是配置或环境
- claim 依赖某个数学上不可能满足的条件
- 输入空间、长度边界、类型系统或状态机结构使 exploit 路径天然闭合
- 继续重试只会浪费时间，且不会提高证据质量

## 常见模式

### 1. 整数或长度边界不可能

例如：

- x86_64 上把 `size_t` 路径描述成“4GB overflow”，但真实代码早在更早层就裁剪
- 某个长度字段在解析前已被限定到更小范围

### 2. 状态机路径不可达

例如：

- claim 假设某个危险分支可在未认证状态进入，但源码显示前置状态根本无法满足
- gadget chain 需要同时满足互斥状态

### 3. 算法单调性或变换特性阻止利用

例如：

- 某个正则路径经预处理后不再具备指数级回溯条件
- 输入在进入敏感点前一定会被 canonicalize 到安全形式

### 4. 组合约束互斥

例如：

- 想要同时触发 A 和 B，但 A 的成立条件会让 B 永远失效
- claim 依赖“类在 classpath 上”和“该类不可解析”这类互斥前提

## 证伪链条

按下面顺序输出证伪过程：

1. 原 claim 是什么
2. 关键 exploit 假设是什么
3. 代码或算法在哪一层打破了这个假设
4. 这个阻断是结构性的，还是仅当前环境特有
5. 因此 verdict 为什么应是 `rejected` 而不是 `inconclusive`

## 证伪模板

```yaml
algorithmic_falsification:
  original_claim: "..."
  critical_assumption: "..."
  contradiction_point: "..."
  evidence_type: "code-structure | numeric-bound | state-machine | algorithmic-property"
  environment_specific: false
  verdict_implication: "rejected"
  notes: ""
```

## `result.json` 记录建议

```json
{
  "verdict": "rejected",
  "whitebox_analysis": {
    "rejection_reason": "algorithmic-impossibility",
    "blocking_layer": "parser length normalization",
    "blocking_mechanism": "input is clamped before overflow-sensitive allocation"
  }
}
```

## 相关能力

- `whitebox-analysis.md`：先用它定位真正的阻断点
- `architecture-assessment.md`：当问题本质上是平台/架构层不可能时，通常应更早拦截
- `verification-routing.md`：一旦确认是结构性证伪，应停止继续升级验证模式

## 例子

### “理论上可以溢出”但实现上不能

报告声称一个长度字段可导致大整数溢出，但源码显示它先被解析为有界整数，再在进入敏感分配前经过额外上限裁剪。这里不是 PoC 不够强，而是 exploit 假设从一开始就不成立。

### “理论链”在状态机上闭合

某 claim 依赖服务先进入 A 状态再跳到 B 分支，但源码中 B 分支只有在 A 未发生时才可达。此时继续调 payload 没意义，应直接给出状态机层证伪。

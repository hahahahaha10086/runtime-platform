# Capability: whitebox-analysis

## 目的

当 blackbox 测试不足以确认或否定一个 `claim` 时，whitebox analysis 提供内部可观测性，用来定位拦截点、追踪决策链，并产出 verdict。

这个能力主要用于两类场景：

1. blackbox 测试产出了歧义证据，并被 orchestrator 触发升级
2. candidate type 天然要求源码级或插桩分析，例如内存破坏、内部 gadget chain

## 什么时候使用 Whitebox

在以下情况使用 whitebox：

- 外部行为无法区分“漏洞被触发”和“防御成功阻止”
- 问题位于 parser、反序列化链或内部状态机中，外部没有可见输出
- 出现了 crash，但根因未知
- claim 涉及 gadget chain 或 class loading 路径，且没有外部可见副作用

不要用 whitebox 去确认 blackbox 已经充分证明的 claim。对一个已被明确确认的 blackbox 结果再补插桩，不叫 whitebox escalation，而是无必要工作。

## 定位拦截点

whitebox 的核心问题是：**防御是在什么时候触发的，它发生在跨越安全边界之前还是之后？**

步骤：

1. 从入口点往敏感操作方向阅读相关代码路径
2. 找出输入第一次被消费的位置
3. 追踪所有过滤、校验或标准化逻辑
4. 定位最早可能阻止执行的防御检查点
5. 判断该检查是在跨越安全边界之前还是之后触发

如果防御是在**边界跨越之前**触发：说明边界没有被违反，verdict 往往是 `rejected` 或 `inconclusive`。

如果防御是在**边界跨越之后**触发：说明边界已经被跨越，即使最终效果被拦住，boundary 层面的 `claim` 仍可能是 `confirmed`。

## 失败原因分析

当一个 case 看起来失败时，用 whitebox 判断它属于哪一类：

### `defense-succeeded`

库、运行时或框架实现了真实缓解，并阻断了攻击路径。

信号：

- 代码中存在显式校验、标准化或拦截逻辑
- 拦截发生在敏感操作之前
- 异常类型或日志信息明确指向某个安全控制

影响：verdict 往往是 `rejected`。同时记录阻断机制和所在层，方便后续审阅。

### `precondition-not-met`

claim 理论上成立，但当前环境不满足某个必要条件。

信号：

- 缺少所需模块、配置开关或 classpath 元素
- 版本不匹配：当前构建里脆弱代码路径已被移除或改写
- 现有部署拓扑下攻击面不可达

影响：verdict 应为 `inconclusive` 或 `parked`。不要永久拒绝它，而应标明“环境需要怎么变，这个 claim 才能继续测试”。

### `proof-gap`

claim 本身合理，但当前测试材料没有覆盖到必要代码路径。

信号：

- PoC 调用了正确的库，但错过了必需的调用序列
- proxy 层在 payload 到达脆弱函数前就把它剥掉了
- 输入形状与脆弱 parser 实际期望不匹配

影响：这通常意味着先做一次 `payload` retry 或 `hypothesis-narrowing` retry，再决定 verdict。

## 插桩选项

| Tool | Use case |
|---|---|
| Java debugger (JDWP) | 追踪类加载、方法调用、异常路径 |
| ASAN / MSAN | 内存破坏根因定位 |
| strace / ltrace | 系统调用与库调用追踪 |
| Valgrind | 内存泄漏与非法访问检测 |
| Custom print instrumentation | Java/Python 最快的选择：给目标类加日志 |
| IDE breakpoints | 复杂反序列化链的交互式单步分析 |

对 JVM 目标来说，如果加临时 debug 日志比挂 JDWP 更快，优先直接改目标类做打印。

## 输出要求

whitebox analysis 后，把结论写入 `result.json`：

```json
{
  "whitebox_analysis": {
    "interception_point": "...",
    "rejection_reason": "defense-succeeded | precondition-not-met | proof-gap",
    "blocking_layer": "...",
    "blocking_mechanism": "...",
    "verdict_implication": "confirmed | rejected | inconclusive"
  }
}
```

同时更新 `case.json`，把分析过程中新增确认或证伪的 preconditions 同步进去。

Legacy source:
- `vuln-validation-model/references/workflow/retry-strategy.md`
- `vuln-validation-model/references/workflow/verification-routing.md`
- `vuln-validation-model/references/core/verification-model.md`

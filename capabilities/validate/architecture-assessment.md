# Capability: architecture-assessment

## 核心原则

有些漏洞说法在某些架构、ABI、内存模型或运行时前提下根本不成立。`architecture-assessment` 的目标，是在写 PoC 前先判断“这个 claim 在当前平台上是否物理可行”。

这一步不是为了保守，而是为了避免把时间花在永远不可能成功的验证路径上。

## 什么时候运行

以下情况应优先执行本能力：

- claim 涉及整数溢出、缓冲区溢出、内存耗尽、地址空间假设
- 报告显式提到特定字长、页大小、对象大小或内存布局
- exploit 依赖平台相关行为，例如 `size_t`、指针宽度、endianness、allocator 特性
- 你怀疑 claim 是“跨平台照抄”，但没有针对当前架构做过约束检查

## 评估框架

### 1. 明确目标平台

记录：

- CPU 架构，例如 x86_64、arm64
- OS / libc / runtime
- 编译模式与关键编译选项
- 相关类型宽度，例如 `size_t`、`int`、`long`

### 2. 明确 exploit 假设

问清楚：

- claim 假设哪个值会溢出？
- 假设的边界是多少？
- 这个边界在当前平台上是否真实存在？

### 3. 对照实现约束

检查：

- 真实代码是否在更早层 already clamp / cast / normalize
- allocator、parser 或 runtime 是否已经限制了输入空间
- 当前平台的地址空间或对象模型是否让 claim 无法落地

## 常见“不成立”模式

### `numeric-bound-impossible`

声称的数值边界在当前平台上根本达不到，或在进入敏感路径前已被裁剪。

### `pointer-model-mismatch`

报告假设 32-bit 或特定内存布局，但当前目标是 64-bit 或完全不同的对象模型。

### `allocator-behavior-mismatch`

claim 依赖某种分配器行为，但当前平台/运行时的 allocator 不满足该假设。

### `resource-envelope-too-small`

理论上需要极端资源消耗，但当前实现会更早失败、限流或拒绝输入。

## Verdict 映射

- 如果架构约束直接否定 claim 的核心假设，应倾向 `rejected`
- 如果只是当前平台不满足，而其他平台可能成立，应倾向 `inconclusive`，并明确写出适用边界
- 如果架构评估支持 claim，才继续写 PoC

## 在 `case.json` 中记录

```json
{
  "architecture_assessment": {
    "platform": "x86_64-linux-glibc",
    "critical_types": {
      "size_t": 8,
      "int": 4
    },
    "claim_feasibility": "not-feasible",
    "reason": "reported overflow size exceeds reachable allocator input on this platform",
    "environment_specific": true
  }
}
```

## 与流水线的关系

- 这是 `poc-authoring.md` 之前的前置判断，不是 PoC 失败后的补救动作
- 与 `algorithmic-falsification.md` 相邻，但更偏平台/架构事实；后者更偏代码结构和数学性质
- 一旦这里已经明确“不具备物理可行性”，应停止继续提高验证强度

## 例子

### x86_64 上的 “4GB overflow”

报告声称通过一个长度字段触发 `size_t` 相关大整数溢出，但在 x86_64 当前实现里，该字段在进入敏感路径前就被限制，且实际内存分配模型也无法按报告方式落地。这种情况应先在架构评估阶段拦截。

### 依赖 32-bit 指针截断的 claim

如果漏洞描述依赖 32-bit pointer truncation，而当前目标只部署在 64-bit 路径上，那么这个 claim 至少对当前环境不成立，不应直接进入高成本 PoC 编写。

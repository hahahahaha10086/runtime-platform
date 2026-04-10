# Capability: evidence-strength

## 目的

在测试结束后，判断收集到的证据是否足以支撑某个 `verdict`。证据强度决定 verdict 层级，也决定是否还需要继续测试。

## 证据质量分层

### Defense-Bypass Signal（防线穿透信号）⚡ [Phase 3 新增]

> **这是针对反序列化 / 类加载类漏洞的特殊分层。适用于 Fastjson、Log4j、Jackson 等场景。**

防线穿透信号证明了**安全防线已被击穿**，即使最终命令执行被高版本 JDK 或 SecurityManager 阻止。

**属于防线穿透信号的观测（应记录到 `bypass_signals`）：**

| 信号 | 含义 |
|---|---|
| `ClassNotFoundException: com.example.MalClass` | 类加载被触发，防线已被绕过（类名到达了 ClassLoader） |
| `[Loaded com.sun.rowset.JdbcRowSetImpl from ...]` | JVM 日志确认第三方类被加载 |
| `autoType is not support` 出现在类解析尝试之后 | checkAutoType 在类部分解析后才触发，说明已穿越边界 |
| `InstantiationException` for gadget class | 类已加载并尝试实例化，只差最终步骤 |
| `JNDI lookup triggered` / DNS 查询记录 | lookup 调用到达了 ClassLoader 层 |
| Gadget chain class names in stack trace | `org.apache.commons.collections.*` 出现在调用链 |

**防线穿透信号就足够了：**
- 不需要命令回显
- 不需要 LDAP/RMI 回连成功
- `status: failed` + `bypass_signals 非空` → 状态机自动判定 `verdict: confirmed`

**容易误判的场景（禁止犯这个错误）：**
- `checkAutoType` 拒绝了一个从未被解析的类 → 防线成功，不是穿透
- 目标直接返回 400 / 禁止 `@type` 字段 → 攻击面不可达，不是穿透
- 连接拒绝 / 网络超时 → 探针问题，跳到 probe-adaptation.md

### Strong evidence

可以直接证明 boundary violation，不依赖推断，也不依赖一长串假设。

示例：

- HTTP 响应体在高权限上下文中包含攻击者可控输出
- 日志或 trace 明确把 payload 和效果直接关联起来
- ASAN 输出或 crash log 直接点名脆弱代码路径
- payload 触发了文件创建或命令输出
- 一个本应被阻止的高权限动作实际执行成功

### Moderate evidence

与 `claim` 一致，但还需要一步推理才能站稳。

示例：

- 响应时间随着输入规模稳定增长
- 日志显示 payload 到达了敏感函数，但尚未捕获副作用
- 系统发生了状态变化，但还不能完全归因到这次特定输入

### Weak evidence

确实看到了异常，但仍然存在多种等价解释。

示例：

- 发送 payload 后出现了通用错误
- 时序异常只出现过一次，无法复现
- PoC 执行时没报错，但 `success signal` 从未被定义
- 环境看起来满足某个 `precondition`，但从未真正验证过

## Verdict 赋值规则

### `confirmed`

要求（满足以下**任一**即可）：

**路径 A — 防线穿透（bypass 路径）：**
- `bypass_signals` 字段非空，且包含已知类加载 / Gadget 触发信号
- 申报方式：`status: failed` + `bypass_signals 非空` + `suggested_next_action: terminate_case`

**路径 B — 完整 boundary violation：**
- 至少存在一条 `strong evidence`
- 观察到的效果与 `claim` 的 `boundary type` 一致
- 效果可归因于测试 payload
- 可重复性为 `stable` 或 `one-shot`

### `likely`

要求：

- 证据为 `moderate` 或 `strong`，但仍不完整
- 还存在一些歧义
- 可重复性为 `flaky`，或条件边界不够清晰

### `inconclusive`

要求：

- 存在证据，但不足以区分"claim 成立"和"还有其他解释"
- Preconditions 未完全确认
- 多次运行结果不一致

### `rejected`

要求：

- 关键 `precondition` 被证伪
- 观察到的效果与声称的 boundary violation 不一致
- claim 所描述的机制已被证明不适用

## Access 与 Value 评估

### Access type

使用紧凑格式：`<access_type> @ <scope> as <principal>`

| Access type | 含义 |
|---|---|
| `metadata-influence` | 输入到达了受信层，但没有获得更高权限 |
| `unauthorized-read` | 未经授权读取了受保护数据 |
| `unauthorized-write` | 未经授权修改了受保护状态 |
| `route-control` | 流量被重定向到攻击者控制的目标 |
| `app-admin` | 未经授权执行了管理级应用动作 |
| `code-exec` | 发生了可归因的代码执行 |
| `class-load` | 成功触发了第三方类加载（防线穿透级别） |
| `shell` | 获得稳定、交互式或可重复的任意命令执行 |
| `lateral-access` | 访问跨越到了另一个节点、服务或信任边界 |

如果某一部分未知，就写 `unknown`。

### Value label

| Label | 含义 |
|---|---|
| `high-priority` | 远程可达，且进入 execution / privilege / data 边界，链路价值高 |
| `conditional` | 漏洞真实存在，但依赖较特殊条件或邻接弱点 |
| `low-value` | 很难到达、影响弱，或主要停留在理论层面 |

## 不应被当作证据的内容

- 没有高权限上下文的输入回显
- 没有确认高权限动作的 HTTP 200
- 只有服务 crash，没有 boundary violation 证明
- 假定发生了 callback，但未验证
- 只看到 header reflection，没有证明确实被 trusted layer 消费
- 把环境名或版本号本身当成影响证明

## 证据记录

```json
{
  "verdict": "confirmed",
  "bypass_signals": ["ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl"],
  "evidence": {
    "primary": "...",
    "supporting": ["..."],
    "failure_signals": ["..."]
  },
  "access_type": "class-load @ jvm as deserializer",
  "value": "high-priority"
}
```

Legacy source:
- `vuln-validation-model/references/core/verification-model.md`
- `vuln-validation-model/references/core/access-and-value.md`
- `vuln-validation-model/references/workflow/evidence-presentation.md`

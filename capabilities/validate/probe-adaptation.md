# Capability: probe-adaptation

## 核心原则

**一次 probe 失败，不等于漏洞不存在。它只说明“这个 probe 面向这个目标，没有产出可观测结果”。**

在把 probe 失败解读成漏洞 verdict 之前，先回答一个问题：

> **失败是因为漏洞不存在，还是因为 probe 本身不是这个目标的正确仪器？**

这两种情况需要完全不同的响应。前者走向 `rejected`，后者应该做 probe redesign。

## 通用失败诊断框架

probe 失败时，先读懂失败信号，再下结论。失败信号是目标的诊断语言。

### Layer 1: Probe 是否真正到达目标？

如果出现：

- Connection refused / timeout
- DNS failure
- TLS handshake error
- Firewall drop

这属于**基础设施问题**，不是漏洞结论。先修连通性。

### Layer 2: 目标是否拒绝了 probe 的协议？

如果出现：

- Connection reset mid-stream
- Broken pipe / pipe error
- probe 期待合法响应，但收到无法解析的内容
- Protocol upgrade required（例如 HTTP 426）
- ALPN / version / cipher 协商失败

这属于**协议不匹配**。probe 用错了版本、分帧方式或传输层。该改的是 probe 协议，不是 payload。

### Layer 3: 目标是否理解 probe 的 payload 形状？

如果出现：

- 你认为语法没错，但收到 `400 Bad Request`
- `415 Unsupported Media Type`
- 应用层 parse error，且未到达脆弱函数
- 你确信发出了请求，但日志里完全没有对应记录

这属于**payload / format 不匹配**。输入形状和目标 parser 真实期望不一致。

### Layer 4: 观测点是否正确？

如果出现：

- 响应成功，但没有任何日志
- 日志写到了其他文件
- 日志缓冲还没 flush
- 副作用发生在其他服务上

这属于**观测点问题**。事件可能已经发生，只是你没在对的位置看。

## 通用 Probe 重设计协议

识别出失配层之后，按这个顺序处理：

1. 显式命名失配：在 round notes 里写清楚失败位于哪一层、你从信号推断了什么
2. 隔离要改的层：不要同时改协议和 payload
3. 只做最小变更：只替换 transport / format / observation layer，断言逻辑保持不变
4. 先验证 baseline connectivity：不要一上来就加 payload，先确认新 probe 能拿到正常响应
5. 然后再用重设计后的 probe 重跑原测试

## 协议栈推断

遇到传输层失败时，按顺序回答：

1. 目标配置里写的是什么？先读配置，不要猜。
2. 前面是否还有 proxy 或 gateway？真正相关的协议可能发生在 frontend 和 backend 之间。
3. 错误信息具体提到了什么？多数报错都在字面上告诉你“期望什么、实际来了什么”。
4. 脆弱函数本身要求什么？如果 CVE 指向某条特定协议路径，就从脆弱函数倒推入口点。

## 选择替代探针

确认当前 probe runtime 不适合目标所需协议后，选择新 probe 时看这些标准：

- 是否原生支持目标协议，而不是靠兼容垫片
- 是否能发出目标真正期望的 payload 结构
- 是否能覆盖你需要的观测点，例如响应 header、后端日志、侧信道时序
- 是否足够小，能把注意力集中在相关行为上

优先参考目标自己的官方 client、SDK 或 reference implementation，它们通常最贴近目标实际期望。

## 扩展观测点

当 probe 已经到达目标，但“看不到结果”时：

1. 加第二条观测通道，不要只看 probe 自身响应
2. 插入网络抓包，独立记录发出了什么、回来了什么
3. 加 backend echo service，尤其适合 metadata / trust 类问题
4. 检查日志缓冲，必要时显式 pause 或 flush

## 输出记录

完成 probe adaptation 后，在 round notes 里记录：

```yaml
probe_adaptation:
  original_probe_runtime: "<language/library>"
  original_probe_protocol: "<protocol version>"
  failure_signal: "<exact error message or behavior>"
  failure_layer: "connection | protocol | payload-format | observation-point"
  inferred_mismatch: "<what the signal implies about the target's expectation>"
  replacement_probe_runtime: "<new language/library>"
  replacement_probe_protocol: "<new protocol>"
  baseline_verified: true
  retry_result: "success | failure | blocked-at-different-layer"
  notes: ""
```

## 相关能力

- `poc-authoring.md`：当 probe 形状稳定后，再把它固化成正式 PoC
- `whitebox-analysis.md`：当 probe 已进入目标，但结果仍有歧义时使用
- `verification-routing.md`：如果 probe 重设计后发现原先假设的 boundary type 都变了，应重新路由

## Reference Case

**HTTPD vuln-4（HTTP/2 header trust）**  
最初使用 Python `requests`（HTTP/1.1）时失败，并报出类似后端状态行读取错误。这个信号说明 proxy 与 backend 之间其实在走 h2c（明文 HTTP/2），而不是 HTTP/1.1。换成 Node.js `http2` 模块后，协议层失配消失，观测点也成功触发。

这本质上是一个 **Layer 2 protocol mismatch**。同样的模式也会出现在 gRPC、WebSocket upgrade 和自定义二进制分帧协议上。

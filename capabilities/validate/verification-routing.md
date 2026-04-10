# Capability: verification-routing

## 目的

给定一个已标准化的 case，选择合适的验证路径。路由依据是 `boundary type`、`candidate type` 和安全容忍度，而**不是**项目名或个人偏好。

## 路由顺序

始终按这个顺序路由：

1. 确认 preconditions 已满足，或标记未满足项
2. 识别主 `boundary type`
3. 为该 `boundary type` 选择默认 `verification mode`
4. 选择安全等级
5. 定义主 `success signal`
6. 只有到这一步，才选择 payload、工具或具体步骤

不要从“先跑一下 PoC 看看会发生什么”开始。

## 验证模式选择

### 按 boundary type

| Boundary type | Default mode | Notes |
|---|---|---|
| `trust` | `blackbox` | 外部行为通常足以证明 trust violation |
| `privilege` | `blackbox` | 访问控制失败可从外部观测 |
| `data` | `blackbox` | 读写违规可从外部观测 |
| `control` | `blackbox` 或 `hybrid` | 可能需要内部观测确认控制影响 |
| `execution` | `hybrid` 或 `whitebox` | 应用层问题倾向 hybrid；内存安全问题倾向 whitebox |
| `resource` | `blackbox` 或 `hybrid` | crash 类证明通常需要额外观测 |

### 模式定义

**`blackbox`**：只使用外部行为证明 boundary violation，例如 HTTP 响应、时序、可见副作用。不需要源码级插桩。

**`whitebox`**：需要源码、插桩、ASAN 或内部运行时状态。当仅靠外部行为无法确认或否定 `claim` 时使用。

**`hybrid`**：外部行为给出线索，内部观测确认原因。反序列化和复杂逻辑漏洞默认优先考虑该模式。

## 安全等级选择

| Level | When to use |
|---|---|
| `safe-probe` | 确认可达性、前置条件或 trusted sink 输入，不造成破坏 |
| `standard-validation` | 受控条件下的常规测试，预期可重复 |
| `destructive-validation` | 必须通过 crash 或服务中断才能证明 claim，需要隔离环境 |

始终优先选择能证明 `claim` 的最低安全等级。

## Candidate-Type Routing Shortcuts

### `auth-bypass`

1. 验证端点在无凭证情况下可达
2. 验证可见到高权限内容
3. 确认至少一个高权限动作执行成功
4. 记录 scope 与 principal

常见错误：只因为端点可访问，就把它记成“confirmed auth bypass”，却没有验证高权限动作。

### `deserialization`

1. 证明攻击者可控的类型或对象图进入危险代码路径
2. 证明 payload 导致了副作用
3. 区分：对象构造 ≠ 代码执行 ≠ shell 控制

常见错误：把 parse error 或 class-not-found 异常当成执行证明。

### `dos` / `redos`

1. 建立基线响应时间或资源基线
2. 逐步增加输入强度
3. 比较 benign 与 malicious 输入行为
4. 只有在弱证据不足时，才升级到 destructive validation

常见错误：把单次慢响应或单次 crash 当作唯一证据。

### `header-trust`

1. 证明冲突或可控元数据到达 trusted layer
2. 证明 trusted layer 记录或消费了该元数据
3. 判断“仅元数据影响”是否已经足够，还是还需要证明下游利用

常见错误：只看到 header reflection，却没有确认 trusted consumption。

### `memory-corruption`

1. 确认脆弱代码路径可达
2. 接入 sanitizer（ASAN、MSAN 或 Valgrind）或调试器
3. 捕获直接的内存安全证据
4. 区分存在性证明与可利用性证明

常见错误：没有 sanitizer 输出的 crash 被当作 RCE 证据。

## Escalation Rule

只有在以下情况下，才升级到更高风险或更具侵入性的模式：

- 当前模式无法证明或证伪 `claim`
- 当前模式给出的证据有歧义
- 人工审核明确要求更强证明

如果当前模式已经足够，就停下。不要为了“结果更漂亮”继续升级。

## Advanced Escalation Paths

这些路径在标准 `blackbox -> whitebox` 升级后仍不足以解决问题时启用。

### Probe failed but vulnerability status is unknown

先看 `probe-adaptation.md`。  
probe 可能用了错误的协议、运行时或观测点。probe 失败不是漏洞不存在的证据。

### PoC fails and whitebox shows the barrier is in the algorithm, not a config

使用 `algorithmic-falsification.md`。  
跟踪代码，识别数学上不可能成立的点，产出结构化证伪。把 verdict 改成 `rejected`，而不是 `inconclusive`。

### Claim involves integer overflow, buffer overflow, or memory exhaustion

在写 PoC 前先执行 `architecture-assessment.md`。  
例如在 x86_64 上，针对 `size_t` 的“4GB overflow”说法在物理上就不成立。应在写永远不会成功的 PoC 之前把它拦住。

### Report's PoC payload produces no observable impact

使用 `payload-derivation.md`。  
读取目标的真实配置，推导当前规则集下的最坏情况 payload。报告里的通用 payload 可能根本不是为你的实际配置写的。

Legacy source: `vuln-validation-model/references/workflow/verification-routing.md`

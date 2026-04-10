# Capability: case-normalization

## 目的

在任何测试开始之前，把原始漏洞 `candidate` 标准化成结构化、可测试的 `claim`。未标准化的 case 无法被稳定地路由、测试或判定 verdict。

## 什么叫 Normalization

Normalization 会把原始报告、描述或假设转换成：

1. 一句话、单一、可测试的安全 `claim`
2. 一个 `boundary type` 分类
3. 一个 `candidate type` 标签
4. 一份已确认或已标记状态的 `precondition` 列表
5. 一个明确定义的 `success signal`

不要为了“省时间”跳过 normalization。跳过它只会导致错误路由、无意义重试和脆弱 verdict。

## 分步标准化

### Step 1: 写出 claim 句子

格式：

`An attacker who [conditions] can [boundary violation] by [mechanism], resulting in [impact].`

规则：

- 只写一句话
- 写出具体 mechanism，不要只写泛泛描述
- 不要把不确定性塞进 `claim` 句子里；把它拆到 `preconditions` 里
- 如果一句话都写不清，这个 `candidate` 还没准备好进入测试

### Step 2: 分类 boundary type

必须且只能选一个：

| Type | 含义 |
|---|---|
| `control` | 攻击者获得了本不该控制的数据或行为 |
| `trust` | 系统信任了本不该信任的输入、来源或身份 |
| `execution` | 攻击者触发了本不该执行的代码或命令 |
| `resource` | 攻击者以不成比例的方式消耗了资源 |
| `data` | 攻击者读、写或污染了本不该接触的数据 |
| `privilege` | 攻击者获得了超出其应有范围的权限 |

boundary type 决定默认验证路径。

### Step 3: 赋予 candidate type

常见类型：`deserialization`、`auth-bypass`、`dos`、`redos`、`memory-corruption`、`header-trust`、`ssrf`、`path-traversal`、`sqli`、`rce`。

这只是用于路由和模式识别的标签，不是最终 verdict。

### Step 4: 标记 preconditions

枚举该 `claim` 依赖的每一个条件。对每个条件标记：

| Status | 含义 |
|---|---|
| `confirmed` | 已被独立验证为真 |
| `unconfirmed` | 看起来合理，但尚未核实 |
| `contradicted` | 已被验证为假或不存在 |

常见 precondition 类别：

- 版本范围
- 模块或插件是否启用
- 运行时配置开关
- 网络拓扑
- 认证状态
- classpath 或 library 是否存在

不要把 `unconfirmed` 当作 `confirmed`。如果关键 `precondition` 仍未确认，应先验证它，再测试这个 `claim`。

### Step 5: 定义 success signal

什么样的可观测输出，才能明确证明 `boundary violation` 已发生？

规则：

- 这个信号必须能在所选 `verification mode` 中被观测到
- 它必须可归因于测试输入，而不是背景噪声
- 优先使用直接信号：命令输出、文件创建、日志行、HTTP 响应内容
- 避免模糊信号，如“服务响应了”“没有报错”“看起来成功了”

## 输出格式

把标准化结果写入 `case.json`：

```json
{
  "claim": "...",
  "candidate_type": "...",
  "boundary_type": "...",
  "preconditions": { "version_requirement": "confirmed", "...": "..." },
  "verification_plan": {
    "expected_signal": "..."
  }
}
```

Legacy source:
- `vuln-validation-model/references/core/case-model.md`
- `vuln-validation-model/references/core/verification-model.md`

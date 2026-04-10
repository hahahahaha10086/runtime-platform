# Capability: artifact-ingestion

## 目的

在任何测试开始之前，把原始漏洞材料整理成干净、标准化的候选集合。输入可能是报告、PoC 源码、笔记、翻译稿，或质量参差不齐的 AI 生成结果的混合体。

这一步的目标**不是**验证漏洞，而是把混乱材料转换成结构良好、可被流程消费的候选集。

## Ingestion 原则

1. 保留来源可追溯性，每个 candidate 都必须能回溯到原始材料。
2. 按 `claim` 拆分，而不是按文件拆分；一个文件里可能有多个 `claim`，一个 `claim` 也可能跨多个文件。
3. 低置信度 candidate 可以保留，但必须明确标注。
4. 不要让翻译摘要或 AI 生成命名主导 case 定义。

## Ingestion 步骤

### Step 1: 盘点材料

对每份材料记录：

- 路径
- 文件类型
- 是否已有 candidate 标题或 ID
- 明显重复项

这个阶段先回答：

- 哪些文件是报告？
- 哪些文件是可运行 PoC？
- 哪些文件只是解释、翻译或补充说明？
- 是否有多个文件在描述同一漏洞，只是名称不同？

### Step 2: 分类信号质量

给每份材料打一个标签：

| Label | 含义 |
|---|---|
| `report` | 结构化描述，包含标题、影响和预期证据 |
| `poc` | 试图触发该 `claim` 的可运行代码 |
| `supporting-note` | 补充上下文，但不是主证据 |
| `translation` | 对其他材料的转述，没有新增技术内容 |
| `duplicate` | 与已有材料描述的是同一 `claim` |
| `unknown` | 类型不清晰，应按低置信度处理 |

低信号材料包括：极小文件、占位文件、纯翻译稿、几乎空的 PoC 壳子。不要忽略它们，但也不要让它们成为 case 定义的锚点。

### Step 3: 提取 candidate claims

从每份材料中提取：

- 漏洞标题
- 受影响组件
- 声称的影响
- 前置条件
- PoC 方法
- 成功标准

每个 claim 最终应被归一成一句话。如果一份材料里有多个 `claim`，就拆成多个 candidate。

### Step 4: 去重与合并

满足下列条件时，可合并为同一个 `case`：

- 受影响组件相同
- 攻击者可控输入相同
- boundary type 相同
- 核心 success signal 相同

满足下列情况时，应拆成多个 `case`：

- 组件相同，但 boundary type 不同
- 一个 `claim` 只是存在性证明，另一个 `claim` 讨论 privilege 或 execution
- 报告与 PoC 对“成功”的定义根本不一致

### Step 5: 赋予 ingestion 置信度

这不是最终 verdict，只用于指导清洗成本和验证优先级。

| Level | 含义 |
|---|---|
| `high` | 技术 `claim` 清晰，`success signal` 定义明确 |
| `medium` | claim 基本合理，但条件或信号不完整 |
| `low` | 推测性强、描述模糊，或证据基础很弱 |

### Step 6: 创建初始 case 记录

在 ingestion 阶段，只填写材料本身能够支撑的字段。最小必填字段：

- `case_id`
- `title`
- `source_artifacts`
- `claim`
- `candidate_type`
- `boundary_type`
- `state`: `new` 或 `triaged`
- `notes`

不要凭空捏造材料中没有体现的 `precondition` 状态或 `success signal`。

## AI 生成材料中的常见陷阱

- 同一个漏洞换了不同 ID 后被重复计算
- 一条 exploit chain 被拆成多个“发现”，但本质上应是一个 case
- 报告声称是 RCE，但 PoC 实际只证明了 crash
- 翻译稿看起来比原始技术材料更权威
- PoC 文件名看似对应某个目标点，但代码本身并没有真正测试那个点

## 输出

完成 ingestion 后，应产出：

- 材料清单
- 带 `ingestion confidence` 的 `candidate` 列表
- 每个 `candidate` 的初始 `case` 文件（`case.json` 或 `case.yaml`）
- 重复项 / 合并建议列表
- 未解决歧义列表

Legacy source: `vuln-validation-model/references/workflow/artifact-ingestion.md`

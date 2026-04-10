# Capability: runbook-extraction

## 目的

在任何探针或 PoC 执行之前，先从 `source_materials` 中**系统性地提取复现剧本**。
这是阶段二"剧本驱动执行"的核心能力：把报告文档和研究笔记中已有的工作方法直接变成执行单元，
而不是从零开始盲目探索。

> **原则：如果原始材料里已经有人做过了，就不要重复发明轮子。先照图施工，再自行改良。**

---

## 何时必须执行 Runbook Extraction

每次进入 `validate` 阶段（无论 blackbox 还是 whitebox）时，**第一步强制执行本能力**，条件是：

- `case.source_materials` 列表非空
- 或者 `context/case.json` 中存在有效的 `source_materials` 路径

如果 source_materials 为空，跳过本能力，直接进入 `validate-skill.md` Step 2。

---

## Step 1: 全文扫描 source_materials

对每个 source_materials 文件，**完整读取全文**（不要只读摘要或文件名）。
记录以下关键段落的位置（章节名 / 行号）：

| 信号标记 | 说明 |
|---|---|
| `### 复现步骤` / `### Reproduction Steps` | 标准化漏洞复现流程 |
| `### 审核人工取证复现流程` | 高优先级：人工验证剧本 |
| `### PoC` / `### Proof of Concept` | 可能包含完整 PoC 代码 |
| `### 环境准备` / `### Setup` | 前置依赖与环境配置 |
| ` ```java` / ` ```python` / ` ```bash` | 可直接执行的代码块 |
| `mvn` / `gradle` / `javac` / `java -cp` | 构建与执行命令 |
| `ClassNotFoundException` / `[LOADED]` | 类加载观测信号（Fastjson 类漏洞特征） |

---

## Step 2: 提取可执行单元

从扫描结果中提取**可直接执行的最小单元**，按以下优先级排序：

### 优先级 1：完整复现剧本（首选）

文档中存在明确的分步说明，包含命令和预期输出。

提取格式：

```yaml
runbook:
  source: "<文件路径>#<章节名>"
  type: "step-by-step"
  steps:
    - action: "编译 PoC"
      command: "mvn compile -f poc/pom.xml"
      expected_output: "BUILD SUCCESS"
    - action: "执行 PoC"
      command: "java -cp target/poc.jar:target/libs/* com.example.Exploit"
      expected_signal: "ClassNotFoundException: com.pwn.Shell"
  verdict_signals:
    - "ClassNotFoundException"         # 类加载劫持成功标志
    - "JNDI lookup triggered"
    - "Gadget chain executed"
```

### 优先级 2：代码块（次选）

文档中有可运行的代码块，但没有明确的执行步骤说明。

- 直接提取代码，识别其语言（Java / Python / bash）
- 推断执行方式（`java -cp`、`python3 poc.py`、`bash run.sh`）
- 标注缺少哪些上下文（依赖、类路径等）

### 优先级 3：命令片段（兜底）

只有零散的命令片段，没有完整剧本。

- 提取所有 `$` 开头的 shell 命令行
- 提取所有 `java` / `mvn` / `gradle` 命令
- 手动缝合成可运行顺序

---

## Step 3: 环境对齐检查

在执行提取到的剧本前，验证环境满足剧本要求：

| 剧本要求 | 本地环境 | 对齐状态 |
|---|---|---|
| JDK 版本（如 JDK 8） | （从 deployment_context 读取） | ✅ / ❌ |
| 依赖路径（如 commons-collections.jar） | （从 pom.xml 读取） | ✅ / ❌ |
| 网络可达性（如 LDAP 服务） | N/A（library 模式） | 跳过 |
| PoC 文件存在 | （文件系统检查） | ✅ / ❌ |

如果对齐检查发现差异，**优先以本地实际环境为准修正命令**，而不是放弃执行。

---

## Step 4: 执行剧本并对比信号

按提取的剧本顺序执行，每步记录：

- 实际命令（修正后）
- 实际输出（完整，不要截断）
- 与预期信号的对比结果

```yaml
execution_log:
  - step: 1
    command: "mvn package -f E:/project/fastjson2/poc/pom.xml"
    stdout_excerpt: "BUILD SUCCESS"
    matched_signal: true
  - step: 2
    command: "java -cp ... com.example.Exploit"
    stdout_excerpt: |
      [Exploit] Sending payload...
      Exception: com.sun.rowset.JdbcRowSetImpl not found
    matched_signal: "ClassNotFoundException"  # ← 命中
    verdict_contribution: "class_load_bypass_confirmed"
```

---

## Step 5: 剧本差异处理

当执行结果与剧本预期不一致时：

| 差异类型 | 处理策略 |
|---|---|
| **命令路径不对** | 修正路径，重试，无需升级 |
| **依赖缺失** | 从 `pom.xml` 补全依赖，重试 |
| **类名/包名变更** | 查阅源码确认新类名，调整命令 |
| **预期信号未出现但有其他信号** | 检查是否属于等价信号（参见 Phase 3 能力），不要轻易判 `rejected` |
| **完全没有输出/静默失败** | 升级到 `probe-adaptation.md` 分析 |
| **JDK 版本拦截** | 记录为 `precondition-not-met`，转交 Phase 3 依赖穿透策略 |

---

## 输出格式

```yaml
runbook_extraction_result:
  source_files_scanned:
    - path: "E:/project/fastjson2/pocs/FASTJSON2-0001.md"
      sections_found: ["### 审核人工取证复现流程", "```java"]
  extracted_runbook:
    type: "step-by-step"          # step-by-step | code-block | fragment-stitched
    confidence: "high"             # high | medium | low
    steps_count: 3
  execution_summary:
    steps_executed: 3
    signals_matched:
      - "BUILD SUCCESS"
      - "ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl"
    verdict_contribution: "class_load_bypass_confirmed"
  gaps_identified:
    - "LDAP 服务未启动，跳过 JNDI 回连阶段（library 模式下非必要）"
```

---

## 与其他 Capability 的关系

```
runbook-extraction（本页）← 进入 validate 阶段的第一步
    ↓ 提取到剧本
validate-skill.md Step 2（Payload 推演）← 如果剧本不完整，补充推演
    ↓ 执行
evidence-strength.md ← 信号强度评定
    ↓
whitebox-analysis.md ← 如 runtime 防线拦截，进行代码路径分析
```

Legacy reference: 升级计划 `mcp_upgrade_plan_v2.md` 阶段二"执行引擎钩子化"

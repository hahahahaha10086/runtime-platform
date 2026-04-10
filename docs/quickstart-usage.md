# Runtime Platform: AI 协作快速启动指南 (Quick Start)

本文档面向人类（安全工程师或开发人员），指导你如何**通过少量的命令和最简的提示词 (Prompt)** 建立起 "Python 状态机" 与 "AI Agent (人类大脑模拟)" 之间的配合循环。

---

## 宏观交互原理

整个体系抛弃了传统的“人写一大堆 Prompts 给 AI 解释背景”模式。

在这个平台中，**你只需要做一个驱动者：敲 Python 脚本，然后对 AI 说一句话**。
`Python 引擎` 负责输出 Markdown 指令书。
`AI Agent` 负责读指令书，并写出包含结果的 `result.json`。
`Python 引擎` 再读走 `result.json`，继续产出下一道指令书，周而复始。

---

## 典型操作流转演练 (Workflow Walkthrough)

假设我们现在要针对某 Java 代码组件启动一次命名为 `CASE-CVE-2026-001` 的漏洞验证。

### Step 1: 启动状态机，下达首个指令
在终端（Terminal）定位到平台目录，运行 Orchestrator 的核心调度命令（假设 CLI 已经封装完毕，目前你可以通过 Python 方法触发）。调度器会自动拷贝标准目录，读取状态，并产生第一封**对 AI 的诏书**。

```bash
cd D:\project\vuln-validation-model\runtime-platform

# 初始化并针对你的目标代码下发指令
python -m orchestrator.cli run --case-id CASE-CVE-2026-001 --target "D:\your\target\repo\path"
```

**此时发生了什么？**
Python 程序在项目下生成了 `workspaces/CASE-CVE-2026-001/instructions/next_instruction.md`。

### Step 2: 唤醒 AI Agent，开始无人值守验证
打开你的大模型/智能 IDE 对话框，将这个任务无缝移交给 AI（比如我）。
在对话框粘贴如下极其简单的魔法指令词：

> **“有新的验证任务。请读取 `D:\project\vuln-validation-model\runtime-platform\workspaces\CASE-CVE-2026-001\instructions\next_instruction.md`，使用里面推荐的 Skills 查阅行动守则，完成后严格写出 result.json。”**

**此时发生了什么？**
AI Agent 看到这就完全明白了。它会在后台疯狂执行工具调用：
1. `view_file` 读指令 MD。
2. 发现自己要部署，去查阅 `capabilities/deploy/deploy-skill.md` 怎么做靶场。
3. 把代码编译起来，甚至自己去查端口连通性。
4. 最终遇到报错或者部署成功，AI 会依照死命令将其写进 `workspaces/CASE-CVE-2026-001/results/result.json` 中，并在屏幕上对你回复：“工作完成。”

### Step 3: 系统回收结果，判断是否结束
你在终端再次敲下推进状态的命令，或者将它放到 crontab / shell loop 循环里执行：

```bash
# Agent 结束了本回合，推进状态机消化它
python -m orchestrator.cli step --case-id CASE-CVE-2026-001
```

**此时发生了什么？**
* Python 状态机会抽走刚写的 `result.json`。
* 评估刚才 AI 是成功了还是被防火墙拦截了（比如报错了 `deploy_failure_category: env-failure`）。
* 更新状态机计数（比如 `retry_count` 变成 1）。
* 再次生成全新的那份 `next_instruction.md`（内容会改变，告诉 AI：“你刚才失败了，请尝试走 probe 探针重构策略调整 payload！”）。

### Step 4: 通知 AI 进入重试回合
你只需要在聊天框里按一下方向键向上重发指令，或者用极短的话告诉它：

> **“指令有更新，继续执行 `next_instruction.md`।”**

---

## 如果你要复制给别人用？

如果你把这个 `runtime-platform` 整个打包给你的同事，或者在 CI/CD 流水线运行：
1. **无需改代码**：内部没有绝对路径硬编码（除了外部传递的 Workspace ）。
2. **无需额外培训 Agent**：你不需要在 System Prompt 里写几千字的黑客规则，所有的心智模式 (Skills) 都以文件沉淀在 `capabilities/` 里面了。只要 Agent 开关打开并接收到**“去读 `next_instruction.md`”**这句话，它瞬间就能变成顶尖攻防专家。

这就完成了将非结构化的大模型，彻底塞进“工业化状态机”流水线的伟大工作！

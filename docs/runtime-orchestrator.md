# Runtime Orchestrator

## 目的

这份文档定义了那些从旧 deploy / validate skill 入口文档中迁移出来的 runtime 职责。

Orchestrator 是运行时控制层。它不替代 deploy 或 validate 的推理能力。它负责控制：

- workspace 初始化与恢复
- 指令生成
- 结果消费
- 重试计数
- 升级
- 终态决策

## 核心循环

v1 循环被刻意保持得很小：

1. 初始化或恢复一个 case workspace
2. 读取 `context/case.json` 与 `context/run.json`
3. 写出一份 `instructions/next_instruction.md`
4. 等待一份 `results/result.json`
5. 消费这份结果
6. 更新 `case.json` 与 `run.json`
7. 决定是否重试、升级、停止或请求人工复核

## 契约

Orchestrator 会读取和写入 `runtime-platform/contracts/` 下的 runtime 契约：

- `case.schema.json`
- `run.schema.json`
- `result.schema.json`
- `deployment-context.schema.json`
- `next-instruction.template.md`

## 职责边界

### Deploy 与 validate skills 应该负责：

- 仓库理解
- case 标准化
- 当前轮次内的路径选择
- 证据解释
- 结构化轮次输出

### Orchestrator 应该负责：

- 状态迁移
- 重试计数器
- 升级阈值
- 终态 case 决策
- 下一轮生成

## 当前实现

当前 Python 实现在 `runtime-platform/orchestrator/` 中，支持：

- 单 case workspace
- 基于文件的轮次控制
- deploy 到 validate 的切换
- blackbox 重试与 whitebox 升级
- `confirmed`、`rejected`、`manual-review` 等终态结果

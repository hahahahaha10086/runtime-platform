# Python Orchestrator

这个包实现了面向单个 case 的 v1 runtime 循环：

1. 初始化或恢复一个 workspace；
2. 决定下一轮动作；
3. 写出 `next_instruction.md`；
4. 等待 `result.json`；
5. 消费结果；
6. 更新 `case.json` 与 `run.json`。

初版实现刻意保持简单：

- 一次只处理一个 case；
- 基于文件驱动契约；
- 不使用 daemon；
- 每次进程调用只推进一轮。

## 本地使用

执行一轮 orchestrator：

```bash
python -m orchestrator.main CASE-0001
```

执行内置 smoke 演示：

```bash
python -m orchestrator.scripts.smoke_demo --case-id CASE-SMOKE-0001 --final-outcome confirmed
```

## Smoke Demo

执行端到端演示：

```bash
python -m orchestrator.scripts.smoke_demo --case-id CASE-SMOKE-0001 --final-outcome confirmed
```

脚本默认会先重置目标 workspace，然后驱动如下流程：
deploy 指令 -> deploy 成功结果 -> blackbox inconclusive 重试
直到进入 whitebox -> whitebox 终态结果。

可选的终态结果：

- `--final-outcome confirmed`
- `--final-outcome rejected`
- `--final-outcome manual-review`

`smoke_test.py` 仍保留为兼容性别名，实际会转发到同一套 demo。

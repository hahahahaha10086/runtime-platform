# Workspace Template

每个 case workspace 都应遵循下面的结构：

```text
<case-id>/
  context/
    case.json
    deployment_context.yaml
    run.json
  instructions/
    next_instruction.md
  results/
    result.json
  evidence/
  runs/
  summaries/
```

`context/` 用来存放长期事实，`instructions/` 存放当前轮次任务，`results/` 存放当前轮次输出，供 orchestrator 消费。

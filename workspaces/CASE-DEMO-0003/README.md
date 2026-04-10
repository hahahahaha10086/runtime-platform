# Workspace Template

Each case workspace should follow this layout:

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

`context/` stores long-lived facts, `instructions/` stores the current round
task, and `results/` stores the current round output consumed by the
orchestrator.

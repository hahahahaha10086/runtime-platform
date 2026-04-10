# Next Instruction

- task_id: deploy-deployment-execution-e3f328b2
- phase: deploy
- task_type: deployment-execution
- objective: Execute the selected deployment path and capture deploy evidence.
- required_inputs:
  - context/case.json
  - context/run.json
  - context/deployment_context.yaml
- recommended_skills:
  - deploy-skill
- constraints:
  - Do not expand into later phases.
- stop_condition:
  - Stop after completing the current objective and writing the required output.
- output_contract: results/result.json

# Next Instruction

- task_id: validate-whitebox-analysis-ee8b2be2
- phase: validate
- task_type: whitebox-analysis
- objective: Perform one whitebox analysis round for case CASE-SMOKE-0002 and capture structured findings.
- required_inputs:
  - context/case.json
  - context/run.json
  - context/deployment_context.yaml
- recommended_skills:
  - validate-skill
- constraints:
  - Do not expand into later phases.
- stop_condition:
  - Stop after completing the current objective and writing the required output.
- output_contract: results/result.json

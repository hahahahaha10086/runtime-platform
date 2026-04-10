# 下一步指令

- task_id: <task-id>
- phase: <deploy|validate|review>
- task_type: <task-type>
- objective: <单轮目标>
- required_inputs:
  - context/case.json
  - context/run.json
- recommended_skills:
  - <skill-or-playbook>
- constraints:
  - 不要扩展到后续 phase。
- stop_condition:
  - 完成当前目标并写出要求的输出后立即停止。
- output_contract:
  - results/result.json

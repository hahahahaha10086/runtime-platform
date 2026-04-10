from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..models.case import CaseModel
from ..models.run import RunModel
from .skill_selector import select_skills


def render_instruction(instruction: dict[str, Any]) -> str:
    lines = [
        "# 下一步指令",
        "",
        f"- task_id: {instruction['task_id']}",
        f"- phase: {instruction['phase']}",
        f"- task_type: {instruction['task_type']}",
        f"- objective: {instruction['objective']}",
    ]
    if instruction.get("deploy_failure_category"):
        lines.append(f"- deploy_failure_category: {instruction['deploy_failure_category']}")
    if instruction.get("access_type"):
        lines.append(f"- access_type: {instruction['access_type']}")
    lines.append("- required_inputs:")
    for item in instruction.get("required_inputs", []):
        lines.append(f"  - {item}")
    lines.append("- recommended_skills:")
    for item in instruction.get("recommended_skills", []):
        lines.append(f"  - {item}")
    lines.append("- constraints:")
    for item in instruction.get("constraints", []):
        lines.append(f"  - {item}")
    lines.append("- stop_condition:")
    for item in instruction.get("stop_condition", []):
        lines.append(f"  - {item}")
    lines.append(f"- output_contract: {instruction['output_contract']}")
    if instruction.get("notes"):
        lines.append("- notes:")
        for item in instruction["notes"]:
            lines.append(f"  - {item}")
    lines.append("")
    return "\n".join(lines)


def build_instruction(case: CaseModel, run: RunModel) -> dict[str, Any]:
    required_inputs = ["context/case.json", "context/run.json"]
    if run.phase in {"deploy", "validate"}:
        required_inputs.append("context/deployment_context.yaml")

    # Inject source_materials so the agent always has access to reproduction docs.
    # R-2: annotate paths that don't exist on disk so the agent gets an explicit
    # signal rather than silently receiving an invalid path.
    valid_source_materials_count = 0
    for path in case.source_materials:
        if not path:
            continue
        if path not in required_inputs:
            if os.path.exists(path):
                required_inputs.append(path)
                valid_source_materials_count += 1
            else:
                required_inputs.append(f"{path} [FILE NOT FOUND]")

    # Only inject runbook extraction skill when at least one source file exists.
    has_source_materials = valid_source_materials_count > 0

    recommended_skills = select_skills(case, run, has_source_materials)

    if run.phase == "deploy":
        if run.task_type == "deployment-execution":
            objective = "执行选定的部署路径，并收集 deploy 证据。"
        else:
            objective = f"理解 case {case.case_id} 对应的目标项目，并准备部署路径。"
    elif run.phase == "validate":
        if run.task_type == "whitebox-analysis":
            objective = f"对 case {case.case_id} 执行一轮 whitebox analysis，并产出结构化发现。"
        else:
            objective = f"对 case {case.case_id} 执行一轮 blackbox validation，并产出结构化证据。"
    else:
        objective = f"为 case {case.case_id} 准备当前 review 轮次。"

    return {
        "task_id": run.task_id,
        "phase": run.phase,
        "task_type": run.task_type,
        "objective": objective,
        "required_inputs": required_inputs,
        "recommended_skills": recommended_skills,
        "constraints": [
            "不要扩展到后续 phase。",
            "不要在本轮内修改 case 状态或 retry 计数器。",
        ],
        "stop_condition": [
            "完成当前目标并写出要求的输出后立即停止。"
        ],
        "output_contract": "results/result.json",
        "notes": build_notes(run, has_source_materials=has_source_materials),
        "deploy_failure_category": case.deploy_failure_category,
        "access_type": case.access_type,
    }


def build_notes(run: RunModel, *, has_source_materials: bool = False) -> list[str]:
    notes: list[str] = [
        "使用 runtime-platform contracts 作为结构化输出边界。",
    ]
    if run.phase == "deploy":
        notes.append("先查 deploy capabilities；只有在需要路径选择或修正时再查 deploy playbooks。")
    elif run.phase == "validate":
        if has_source_materials:
            notes.append(
                "【剧本优先】required_inputs 中已注入 source_materials 文件。"
                "进入任何探针执行之前，必须先运行 runbook-extraction.md 全文扫描这些文件，"
                "提取并优先执行其中的复现剧本。只有在剧本缺失或执行失败后，才可切换到自主探索模式。"
            )
        if run.task_type == "whitebox-analysis":
            notes.append("本轮保持在 whitebox，重点关注 interceptor 或机制分析。")
        else:
            notes.append("本轮保持在 blackbox，优先收集最小可复现信号。")
    return notes


def write_instruction(
    path: str | Path,
    instruction_or_case: dict[str, Any] | CaseModel,
    run: RunModel | None = None,
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(instruction_or_case, CaseModel):
        if run is None:
            raise TypeError("当从 case/run model 写入指令时，必须提供 run")
        instruction = build_instruction(instruction_or_case, run)
    else:
        instruction = instruction_or_case
    path.write_text(render_instruction(instruction), encoding="utf-8")

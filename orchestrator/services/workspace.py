from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil

from .. import config
from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..utils.json_io import load_json_dict, write_json
from ..utils.timestamps import now_iso
from ..utils.yaml_io import read_yaml, write_yaml


@dataclass(frozen=True)
class WorkspacePaths:
    root: Path
    context_dir: Path
    instructions_dir: Path
    results_dir: Path
    evidence_dir: Path
    runs_dir: Path
    summaries_dir: Path
    deployment_context_file: Path
    instruction_file: Path
    result_file: Path
    case_file: Path
    run_file: Path


CASE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def validate_case_id(case_id: str) -> str:
    if not CASE_ID_PATTERN.fullmatch(case_id):
        raise ValueError(
            "case_id must contain only letters, digits, hyphens, and underscores"
        )
    return case_id


def build_workspace_paths(case_id: str) -> WorkspacePaths:
    safe_case_id = validate_case_id(case_id)
    root = config.DEFAULT_WORKSPACES_DIR / safe_case_id
    context_dir = root / "context"
    instructions_dir = root / "instructions"
    results_dir = root / "results"
    return WorkspacePaths(
        root=root,
        context_dir=context_dir,
        instructions_dir=instructions_dir,
        results_dir=results_dir,
        evidence_dir=root / "evidence",
        runs_dir=root / "runs",
        summaries_dir=root / "summaries",
        deployment_context_file=context_dir / config.DEPLOYMENT_CONTEXT_FILENAME,
        instruction_file=instructions_dir / config.INSTRUCTION_FILENAME,
        result_file=results_dir / config.RESULT_FILENAME,
        case_file=context_dir / config.CASE_FILENAME,
        run_file=context_dir / config.RUN_FILENAME,
    )


def ensure_workspace(case_id: str) -> WorkspacePaths:
    paths = build_workspace_paths(case_id)
    created = False
    if not paths.root.exists():
        shutil.copytree(config.WORKSPACE_TEMPLATE_DIR, paths.root)
        created = True
        
    for directory in (
        paths.context_dir,
        paths.instructions_dir,
        paths.results_dir,
        paths.evidence_dir,
        paths.runs_dir,
        paths.summaries_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)

    if not paths.deployment_context_file.exists():
        write_yaml(paths.deployment_context_file, DeploymentContextModel().to_dict())
    if not paths.instruction_file.exists():
        paths.instruction_file.write_text("", encoding="utf-8")
    if created and _is_bootstrap_result_file(paths.result_file):
        paths.result_file.unlink(missing_ok=True)
    return paths



def load_result(paths: WorkspacePaths) -> dict:
    return ResultModel.from_dict(load_json_dict(paths.result_file)).to_dict()


def save_result(paths: WorkspacePaths, result: ResultModel | dict) -> None:
    if isinstance(result, ResultModel):
        write_json(paths.result_file, result.to_dict())
    else:
        write_json(paths.result_file, result)


def load_deployment_context(paths: WorkspacePaths) -> dict:
    data = read_yaml(paths.deployment_context_file) or {}
    if not isinstance(data, dict):
        raise TypeError(f"Expected YAML object at {paths.deployment_context_file}")
    return DeploymentContextModel.from_dict(data).to_dict()


def save_deployment_context(
    paths: WorkspacePaths, context: DeploymentContextModel | dict
) -> None:
    if isinstance(context, DeploymentContextModel):
        write_yaml(paths.deployment_context_file, context.to_dict())
    else:
        write_yaml(paths.deployment_context_file, context)


def archive_run_snapshot(paths: WorkspacePaths, run: RunModel | dict) -> Path:
    run_dict = run.to_dict() if isinstance(run, RunModel) else run
    archive_path = paths.runs_dir / f"{run_dict['run_id']}.json"
    write_json(archive_path, run_dict)
    return archive_path


def archive_result_snapshot(paths: WorkspacePaths, result: ResultModel | dict) -> Path:
    result_dict = result.to_dict() if isinstance(result, ResultModel) else result
    archive_path = paths.runs_dir / f"{result_dict['task_id']}.result.json"
    write_json(archive_path, result_dict)
    return archive_path


def clear_result_file(paths: WorkspacePaths) -> None:
    if paths.result_file.exists():
        paths.result_file.unlink()


def _is_bootstrap_result_file(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        payload = load_json_dict(path)
    except Exception:
        return False
    return (
        payload.get("task_id", "") == ""
        and payload.get("summary", "") == ""
        and payload.get("status", "inconclusive") == "inconclusive"
    )


def activate_run_for_instruction(run: dict, instruction: dict) -> dict:
    run["task_id"] = instruction["task_id"]
    run["phase"] = instruction["phase"]
    run["task_type"] = instruction["task_type"]
    run["status"] = "waiting_for_agent"
    run["retry_scope"] = instruction.get("retry_scope", run.get("retry_scope", "none"))
    run["escalation_level"] = instruction.get(
        "escalation_level", run.get("escalation_level", "none")
    )
    run["started_at"] = now_iso()
    run["finished_at"] = ""
    run["last_error"] = ""
    return run


def increment_run_id(run_id: str) -> str:
    match = re.match(r"^(.*?)-(\d+)$", run_id)
    if not match:
        return f"{run_id}-0001"
    prefix, number = match.groups()
    return f"{prefix}-{int(number) + 1:04d}"


def make_task_id(phase: str, task_type: str, retry_count: int) -> str:
    safe_task_type = task_type.replace(" ", "-").replace("_", "-")
    return f"{phase}-{safe_task_type}-{retry_count + 1:03d}"


def build_next_run(previous_run: dict, instruction: dict) -> dict:
    return {
        "run_id": increment_run_id(previous_run.get("run_id", "run-0001")),
        "case_id": previous_run.get("case_id", ""),
        "task_id": instruction["task_id"],
        "phase": instruction["phase"],
        "task_type": instruction["task_type"],
        "status": "waiting_for_agent",
        "retry_count": previous_run.get("retry_count", 0),
        "retry_scope": instruction.get("retry_scope", previous_run.get("retry_scope", "none")),
        "escalation_level": instruction.get(
            "escalation_level", previous_run.get("escalation_level", "none")
        ),
        "instruction_path": previous_run.get(
            "instruction_path", str(Path("instructions") / config.INSTRUCTION_FILENAME)
        ),
        "result_path": previous_run.get(
            "result_path", str(Path("results") / config.RESULT_FILENAME)
        ),
        "started_at": now_iso(),
        "finished_at": "",
        "last_error": "",
    }


def cleanup_workspace(case_id: str, *, archive_mode: bool = True) -> None:
    """Downgrade the workspace to just 'execution evidence' by wiping redundant structured facts.

    This implements Phase 4 Workspace Downgrading. It removes the active state/context
    files that have already been persisted to the DB, leaving only logs/evidence.
    """
    paths = build_workspace_paths(case_id)
    if not paths.root.exists():
        return

    # Delete the active results, instructions, and context files to keep the directory clean.
    # We do NOT delete the summaries or evidence or runs archive.
    if archive_mode:
        for file_path in [
            paths.deployment_context_file,
            paths.result_file,
            paths.instruction_file,
            paths.case_file,
            paths.run_file,
        ]:
            if file_path.exists():
                file_path.unlink()

def prune_workspaces(max_age_days: int = 7, terminal_states: list[str] | None = None) -> dict[str, int]:
    """Prune entire workspace directories for cases that are old and in terminal states."""
    from datetime import datetime, timezone, timedelta
    from .case_service import CaseService
    from .sqlite_store import get_default_store
    
    if terminal_states is None:
        terminal_states = ["confirmed", "rejected", "parked"]
        
    store = get_default_store()
    case_svc = CaseService(store)
    all_cases = case_svc.list_all()
    
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=max_age_days)
    
    pruned_count = 0
    retained_count = 0
    deleted_paths = []
    
    for case in all_cases:
        if case.state not in terminal_states:
            retained_count += 1
            continue
            
        paths = build_workspace_paths(case.case_id)
        if not paths.root.exists():
            continue
            
        case_mtime = datetime.fromtimestamp(paths.root.stat().st_mtime, tz=timezone.utc)
        if case_mtime >= cutoff:
            retained_count += 1
            continue

        # Check if there are any local_fs artifacts registered strictly inside THIS workspace
        from .artifact_service import ArtifactService
        artifact_svc = ArtifactService(store)
        local_artifacts = artifact_svc.resolve_paths(case.case_id)
        
        has_workspace_artifacts = any(
            p.is_relative_to(paths.root) for p in local_artifacts
        )
        
        if has_workspace_artifacts:
            retained_count += 1
            continue
            
        shutil.rmtree(paths.root, ignore_errors=True)
        deleted_paths.append(str(paths.root))
        pruned_count += 1
            
    return {
        "pruned_count": pruned_count,
        "retained_count": retained_count,
        "deleted_paths": deleted_paths
    }


"""OrchestratorService — DB-primary orchestration entry point.

This module encapsulates the full advance-one-cycle logic:
  1. Load case and run state from DB (fall back to file on first boot)
  2. Consume pending result if present
  3. Advance the state machine
  4. Persist updated state to DB (primary) and files (snapshot)
  5. Record every case-state change to the audit log

It intentionally owns no tables of its own.  It composes the repository
layer and the existing state-machine functions, as specified in the
human-agent-service-architecture document (§3.5 / §11).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.run import RunModel
from ..repositories import CaseRepository, DeploymentContextRepository, RunRepository
from ..services.persistence import (
    load_deployment_context,
    load_result,
    save_case,
    save_run,
)
from ..services.result_loader import load_and_validate_result
from ..services.sqlite_store import SQLiteRuntimeStore
from ..services.state_machine import (
    NextStep,
    consume_result,
    create_initial_run,
    decide_next_step,
)
from ..services.workspace import WorkspacePaths, clear_result_file
from ..utils.errors import MissingResultError, RuntimePlatformError, TaskMismatchError


@dataclass(slots=True)
class AdvanceOutcome:
    """Result of one orchestration cycle."""

    action: str          # "issue_instruction" | "await_result" | "terminate" | "blocked"
    case: CaseModel
    run: RunModel
    message: str = ""


class OrchestratorService:
    """Stateless service that advances a case by exactly one cycle.

    Instantiate with a live ``SQLiteRuntimeStore``; call :meth:`advance`
    once per orchestrator invocation.  The store is treated as the primary
    state source.  Workspace files are written as a readable snapshot but
    are NOT authoritative after the first successful DB write.
    """

    def __init__(self, store: SQLiteRuntimeStore) -> None:
        self._store = store
        self._cases = CaseRepository(store)
        self._runs = RunRepository(store)
        self._contexts = DeploymentContextRepository(store)

    def advance(self, case_id: str, workspace: WorkspacePaths) -> AdvanceOutcome:
        """Load → consume result → decide next step → persist → audit."""

        case = self._load_case(case_id, workspace)
        run = self._load_run(case_id, workspace)

        pre_case_state = case.state

        # ── consume pending result ────────────────────────────────────────────
        if run.status in {"waiting_for_agent", "failed"} and workspace.result_file.exists():
            run = self._consume_result(case, run, workspace)
            if run.status == "failed" and run.last_error:
                self._persist(case, run, workspace)
                self._audit(case.case_id, pre_case_state, case.state,
                            reason=f"result validation failed: {run.last_error}")
                return AdvanceOutcome(
                    action="blocked", case=case, run=run,
                    message=f"结果校验失败 for task {run.task_id}: {run.last_error}",
                )

        # ── advance state machine ────────────────────────────────────────────
        deployment_context = self._load_deployment_context(case, run, workspace)
        next_step = decide_next_step(
            case=case,
            current_run=run,
            deployment_context=deployment_context,
        )

        active_run = next_step.run or run
        self._audit(case.case_id, pre_case_state, case.state,
                    reason=f"state machine: {next_step.action}")
        self._persist(case, active_run, workspace)

        if next_step.action == "terminate":
            from ..services.workspace import cleanup_workspace
            cleanup_workspace(case.case_id, archive_mode=True)
            return AdvanceOutcome(
                action="terminate", case=case, run=active_run,
                message=f"Case {case.case_id} entered terminal state: {case.state}",
            )
        if next_step.action == "await_result":
            return AdvanceOutcome(
                action="await_result", case=case, run=active_run,
                message=f"Case {case.case_id} is waiting for task {active_run.task_id}",
            )
        if next_step.action == "issue_instruction":
            active_run.status = "waiting_for_agent"
            self._persist(case, active_run, workspace)
            return AdvanceOutcome(
                action="issue_instruction", case=case, run=active_run,
                message=f"Task {active_run.task_id} instruction issued",
            )

        return AdvanceOutcome(
            action=next_step.action, case=case, run=active_run,
            message=f"Case {case.case_id} requires no action",
        )

    # ------------------------------------------------------------------ load helpers

    def _load_case(self, case_id: str, workspace: WorkspacePaths) -> CaseModel:
        """DB-first load."""
        db_case = self._cases.get_by_id(case_id)
        if db_case is not None:
            return db_case
        return CaseModel(case_id=case_id)

    def _load_run(self, case_id: str, workspace: WorkspacePaths) -> RunModel:
        """DB-first load of the latest run."""
        db_run = self._runs.get_latest_by_case(case_id)
        if db_run is not None and db_run.run_id and db_run.phase:
            return db_run
        return create_initial_run(CaseModel(case_id=case_id))

    def _load_deployment_context(
        self, case: CaseModel, run: RunModel, workspace: WorkspacePaths
    ) -> DeploymentContextModel | None:
        """DB-first load of deployment context; fall back to workspace file."""
        db_ctx = self._contexts.get_by_run(case.case_id, run.run_id)
        if db_ctx is not None:
            return db_ctx
        # Try the latest context for this case (may be from a different run_id)
        db_ctx = self._contexts.get_latest_by_case(case.case_id)
        if db_ctx is not None:
            return db_ctx
        if workspace.deployment_context_file.exists():
            return load_deployment_context(workspace.deployment_context_file)
        return None


    # ------------------------------------------------------------------ consume

    def _consume_result(
        self, case: CaseModel, run: RunModel, workspace: WorkspacePaths
    ) -> RunModel:
        try:
            result = load_and_validate_result(workspace.result_file, run)
            outcome = consume_result(case, run, result)
            clear_result_file(workspace)
            return outcome.run or run
        except MissingResultError:
            return run
        except (TaskMismatchError, RuntimePlatformError, TypeError, ValueError) as exc:
            run.status = "failed"
            run.last_error = str(exc)
            return run

    # ------------------------------------------------------------------ persist

    def _persist(self, case: CaseModel, run: RunModel, workspace: WorkspacePaths) -> None:
        self._store.save_case(case)
        self._store.save_run(run)
        save_case(workspace.case_file, case)
        save_run(workspace.run_file, run)

    # ------------------------------------------------------------------ audit

    def _audit(
        self,
        case_id: str,
        from_state: str,
        to_state: str,
        reason: str = "",
    ) -> None:
        """Record a state transition only when the state actually changed."""
        if from_state == to_state:
            return
        try:
            self._store.record_state_transition(
                case_id=case_id,
                from_state=from_state,
                to_state=to_state,
                reason=reason,
            )
        except Exception:
            pass


# ── module-level convenience ──────────────────────────────────────────────────

def _parse_deployment_context_from_db_dict(d: dict[str, Any]) -> DeploymentContextModel:
    """Reconstruct a DeploymentContextModel from a raw DB row dict."""

    def _j(key: str, default: Any) -> Any:
        raw = d.get(key)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return default

    return DeploymentContextModel(
        context_version=int(d.get("context_version") or 2),
        project_root=d.get("project_root", ""),
        target_project_name=d.get("target_project_name", ""),
        target_environment=d.get("target_environment", ""),
        runtime_stack=_j("runtime_stack_json", {}),
        deployment_status=d.get("deployment_status", "not_started"),
        deployment_strategy=d.get("deployment_strategy", ""),
        selected_entrypoint=d.get("selected_entrypoint", ""),
        entrypoint_candidates=_j("entrypoint_candidates_json", []),
        executed_entrypoint=d.get("executed_entrypoint", ""),
        listen_host=d.get("listen_host", "127.0.0.1"),
        listen_port=d.get("listen_port"),
        base_url=d.get("base_url", ""),
        pid=d.get("pid"),
        process_name=d.get("process_name", ""),
        dependencies=_j("dependencies_json", {}),
        auth=_j("auth_json", {}),
        verification_ready=_j("verification_ready_json", {}),
        blocked_actions=_j("blocked_actions_json", []),
        requires_manual_review=bool(d.get("requires_manual_review")),
        environment_confirmed=bool(d.get("environment_confirmed")),
        environment_compatibility=d.get("environment_compatibility", "unknown"),
        build_status=d.get("build_status", "not_started"),
        run_status=d.get("run_status", "not_started"),
        healthcheck_status=d.get("healthcheck_status", "not_started"),
        raw_evidence_locations=_j("raw_evidence_locations_json", []),
        risk_notes=_j("risk_notes_json", []),
        failure_category=d.get("failure_category", ""),
        wrong_assumption=d.get("wrong_assumption", ""),
        correction_action=d.get("correction_action", ""),
        should_retry=bool(d.get("should_retry")),
    )

from __future__ import annotations

from typing import Any

from ..models.deployment_context import DeploymentContextModel
from ..models.run import RunModel
from ..repositories.deployment_context_repo import DeploymentContextRepository
from ..repositories.run_repo import RunRepository
from ..services.project_profile_service import ProjectProfileService
from ..services.sqlite_store import SQLiteRuntimeStore
from ..utils.timestamps import now_iso


class ContextNotFoundError(Exception):
    pass


class RunMismatchError(Exception):
    pass


class DeploymentContextService:
    """Domain service for deployment context management."""

    def __init__(self, store: SQLiteRuntimeStore) -> None:
        self._repo = DeploymentContextRepository(store)
        self._run_repo = RunRepository(store)
        self._profile_svc = ProjectProfileService(store)

    # ------------------------------------------------------------------ submit

    def submit(
        self,
        case_id: str,
        run_id: str,
        context_data: dict[str, Any],
    ) -> DeploymentContextModel:
        """Validate ownership, persist a deployment context, and backfill project profile.

        Raises ``RunMismatchError`` if *run_id* does not belong to *case_id*.
        """
        run = self._run_repo.get_by_run_id(run_id)
        if run is not None and run.case_id != case_id:
            raise RunMismatchError(
                f"Run '{run_id}' belongs to case '{run.case_id}', not '{case_id}'"
            )

        model = DeploymentContextModel.from_dict(context_data)
        self._repo.upsert(model, case_id=case_id, run_id=run_id)

        # Backfill project-level profile with facts learned in this run.
        # This is intentionally best-effort — a failure here must never block
        # the caller from proceeding with the current case.
        try:
            self._backfill_project_profile(model)
        except Exception:
            pass  # non-fatal: project profile is enrichment, not critical path

        return model

    def _backfill_project_profile(self, ctx: DeploymentContextModel) -> None:
        """Extract reusable deployment facts and write them to the project profile."""
        if not ctx.project_root:
            return

        project_name = ctx.target_project_name or ctx.project_root.split("/")[-1].split("\\")[-1]
        project, _ = self._profile_svc.ensure_project(
            ctx.project_root,
            project_name,
            language=ctx.project_classification.get("language", ""),
            build_system=ctx.project_classification.get("build_system", ""),
            artifact_kind=str(ctx.project_classification.get("artifact_kind", "")),
            project_role=str(ctx.project_classification.get("project_role", "")),
        )

        now = now_iso()

        if ctx.build_status == "success":
            self._profile_svc.record_successful_build(
                project.project_id,
                artifact=ctx.deploy_target_path or "",
            )

        if ctx.deployment_status in {"ready", "deployed", "validated"}:
            self._profile_svc.record_successful_deploy(
                project.project_id,
                entrypoint=ctx.executed_entrypoint or ctx.selected_entrypoint,
                artifact=ctx.deploy_target_path,
                port=ctx.listen_port,
                base_url=ctx.base_url,
                preferred_deploy_target=ctx.deploy_target_path,
            )

        if ctx.failure_category or (
            ctx.build_status in {"failed", "error"}
            or ctx.run_status in {"failed", "error"}
        ):
            reason = ctx.failure_category or ctx.wrong_assumption or "unknown failure"
            self._profile_svc.record_failure(project.project_id, reason=reason)

        if ctx.is_recoverable():
            self._profile_svc.mark_recoverable(project.project_id, is_recoverable=True)


    # ------------------------------------------------------------------ reads

    def get(self, case_id: str, run_id: str) -> DeploymentContextModel:
        """Return the context for (case_id, run_id).

        Raises ``ContextNotFoundError`` if not found even with case fallback.
        """
        ctx = self._repo.get_by_run(case_id, run_id)
        if ctx is None:
            ctx = self._repo.get_latest_by_case(case_id)
        if ctx is None:
            raise ContextNotFoundError(
                f"No deployment context found for case '{case_id}'"
            )
        return ctx

    def get_or_none(self, case_id: str, run_id: str) -> DeploymentContextModel | None:
        """Return the context for (case_id, run_id), or ``None`` if absent."""
        ctx = self._repo.get_by_run(case_id, run_id)
        if ctx is None:
            ctx = self._repo.get_latest_by_case(case_id)
        return ctx

    # ------------------------------------------------------------------ validation gate

    def is_ready_for_validation(self, case_id: str, run_id: str) -> bool:
        """Return True if the environment passes the pre-validation check.

        This is the gate the orchestrator uses to decide whether to issue
        a validate instruction.  A context is "ready" when:
        1. ``deployment_status`` is ``ready`` or ``deployed``
        2. ``is_env_ready()`` (from DeploymentContextModel) returns True
        """
        ctx = self.get_or_none(case_id, run_id)
        if ctx is None:
            return False
        return ctx.is_env_ready()

    def validation_prerequisites(
        self, case_id: str, run_id: str
    ) -> dict[str, Any]:
        """Return a structured diagnostic of validation pre-conditions.

        reason_code values:
          ok                        — ready to validate
          context-not-found         — no deployment context exists yet
          environment-not-ready     — env confirmed but not fully up
          waiting-for-recovery      — stopped-but-recoverable; needs restart
          waiting-for-target-selection — target-mismatch or needs-harness-selection
          manual-review-required    — human gate flagged
        """
        ctx = self.get_or_none(case_id, run_id)
        if ctx is None:
            return {
                "ready": False,
                "reason_code": "context-not-found",
                "reason": "deployment context not found",
                "deployment_status": None,
                "base_url": None,
                "environment_confirmed": False,
                "verification_ready": {},
                "recoverability_status": "unknown",
                "failure_category": "",
                "candidate_targets": [],
            }

        ready = ctx.is_env_ready()

        if ready:
            reason_code = "ok"
            reason = "ok"
        elif ctx.requires_manual_review:
            reason_code = "manual-review-required"
            reason = "manual review required before validation"
        elif ctx.is_recoverable():
            reason_code = "waiting-for-recovery"
            reason = "deployment stopped but recoverable; trigger recovery run"
        elif (
            ctx.failure_category in {"target-mismatch", "needs-harness-selection"}
            or (ctx.has_candidate_targets() and not ctx.deploy_target_path)
        ):
            reason_code = "waiting-for-target-selection"
            reason = f"deploy target issue: {ctx.failure_category}"
        else:
            reason_code = "environment-not-ready"
            reason = "environment not ready for validation"

        return {
            "ready": ready,
            "reason_code": reason_code,
            "reason": reason,
            "deployment_status": ctx.deployment_status,
            "base_url": ctx.base_url,
            "environment_confirmed": ctx.environment_confirmed,
            "verification_ready": ctx.verification_ready,
            "recoverability_status": ctx.recoverability_status,
            "failure_category": ctx.failure_category,
            "candidate_targets": ctx.candidate_targets,
        }

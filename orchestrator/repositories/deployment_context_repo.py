from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from ..models.deployment_context import DeploymentContextModel

if TYPE_CHECKING:
    from ..services.sqlite_store import SQLiteRuntimeStore


class DeploymentContextRepository:
    """Read/write access for the `deployment_contexts` table.

    This is the bridge table between the deploy phase and the validate phase.
    """

    def __init__(self, store: "SQLiteRuntimeStore") -> None:
        self._store = store

    # ------------------------------------------------------------------ write

    def upsert(
        self,
        context: DeploymentContextModel,
        *,
        case_id: str,
        run_id: str,
    ) -> None:
        """Insert or update the deployment context for *(case_id, run_id)*."""
        self._store.save_deployment_context(context, case_id=case_id, run_id=run_id)

    # ------------------------------------------------------------------ read

    def get_by_run(self, case_id: str, run_id: str) -> DeploymentContextModel | None:
        """Return the deployment context for *(case_id, run_id)*, or ``None``."""
        row = self._store._conn.execute(
            "SELECT * FROM deployment_contexts WHERE case_id = ? AND run_id = ?",
            (case_id, run_id),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    def get_latest_by_case(self, case_id: str) -> DeploymentContextModel | None:
        """Return the most recently written context for *case_id*."""
        row = self._store._conn.execute(
            """SELECT * FROM deployment_contexts
               WHERE case_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1""",
            (case_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    # ----------------------------------------------------------- internal

    @staticmethod
    def _row_to_model(row: object) -> DeploymentContextModel:
        d = dict(row)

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
            deployment_subject_type=d.get("deployment_subject_type", ""),
            deploy_target_path=d.get("deploy_target_path", ""),
            target_scope=d.get("target_scope", ""),
            candidate_targets=_j("candidate_targets_json", []),
            recoverability_status=d.get("recoverability_status", "unknown"),
            historical_evidence=_j("historical_evidence_json", {}),
            project_classification=_j("project_classification_json", {}),
        )

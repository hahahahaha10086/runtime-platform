from __future__ import annotations

import atexit
import json
import sqlite3
import uuid
from pathlib import Path
from threading import Lock
from typing import Any

from .. import config
from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..utils.timestamps import now_iso
from .persistence import load_deployment_context, load_result
from .workspace import WorkspacePaths


_DEFAULT_STORE: SQLiteRuntimeStore | None = None
_DEFAULT_STORE_LOCK = Lock()


class SQLiteRuntimeStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or config.DEFAULT_STATE_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._closed = False
        self._configure_connection()
        self._initialize_schema()

    def close(self) -> None:
        if self._closed:
            return
        self._conn.close()
        self._closed = True

    def __enter__(self) -> "SQLiteRuntimeStore":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def mirror_workspace_snapshot(
        self,
        workspace: WorkspacePaths,
        case: CaseModel,
        run: RunModel,
    ) -> None:
        self.save_case(case)
        self.save_run(run)

        if workspace.deployment_context_file.exists():
            context = load_deployment_context(workspace.deployment_context_file)
            self.save_deployment_context(context, case_id=case.case_id, run_id=run.run_id)

        if workspace.result_file.exists():
            result = load_result(workspace.result_file)
            self.save_validation_result(result, case_id=case.case_id, run_id=run.run_id)

    def save_case(self, case: CaseModel) -> None:
        payload = case.to_dict()
        now = now_iso()
        values = (
            case.case_id,
            case.case_id,
            payload.get("normalized_claim", ""),
            payload.get("boundary_type", ""),
            _json_dumps(payload.get("preconditions", [])),
            _json_dumps(payload.get("success_signals", [])),
            payload.get("validation_mode", ""),
            payload.get("safety_level", ""),
            payload.get("state", ""),
            payload.get("verdict", "unknown"),
            payload.get("value_rating", ""),
            _json_dumps(payload.get("notes", [])),
            int(payload.get("retry_count", 0) or 0),
            payload.get("escalation_level", ""),
            payload.get("deploy_failure_category", ""),
            payload.get("access_type", ""),
            _json_dumps(payload.get("source_materials", [])),
            payload.get("last_result_status", ""),
            now,
            now,
        )
        self._conn.execute(
            """
            INSERT INTO cases (
                id, case_id, normalized_claim, boundary_type, preconditions_json,
                success_signals_json, validation_mode, safety_level, state, verdict,
                value_rating, notes_json, retry_count, escalation_level,
                deploy_failure_category, access_type, source_materials_json,
                last_result_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                case_id=excluded.case_id,
                normalized_claim=excluded.normalized_claim,
                boundary_type=excluded.boundary_type,
                preconditions_json=excluded.preconditions_json,
                success_signals_json=excluded.success_signals_json,
                validation_mode=excluded.validation_mode,
                safety_level=excluded.safety_level,
                state=excluded.state,
                verdict=excluded.verdict,
                value_rating=excluded.value_rating,
                notes_json=excluded.notes_json,
                retry_count=excluded.retry_count,
                escalation_level=excluded.escalation_level,
                deploy_failure_category=excluded.deploy_failure_category,
                access_type=excluded.access_type,
                source_materials_json=excluded.source_materials_json,
                last_result_status=excluded.last_result_status,
                updated_at=excluded.updated_at
            """,
            values,
        )
        self._conn.commit()

    def save_run(self, run: RunModel) -> None:
        payload = run.to_dict()
        now = now_iso()
        values = (
            run.run_id,
            run.run_id,
            run.case_id,
            payload.get("task_id", ""),
            payload.get("phase", ""),
            payload.get("task_type", ""),
            payload.get("status", ""),
            int(payload.get("retry_count", 0) or 0),
            payload.get("retry_scope", ""),
            payload.get("escalation_level", ""),
            payload.get("instruction_path", ""),
            payload.get("result_path", ""),
            payload.get("started_at", ""),
            payload.get("finished_at", ""),
            payload.get("last_error", ""),
            now,
            now,
        )
        self._conn.execute(
            """
            INSERT INTO runs (
                id, run_id, case_id, task_id, phase, task_type, status,
                retry_count, retry_scope, escalation_level, instruction_path,
                result_path, started_at, finished_at, last_error, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                run_id=excluded.run_id,
                case_id=excluded.case_id,
                task_id=excluded.task_id,
                phase=excluded.phase,
                task_type=excluded.task_type,
                status=excluded.status,
                retry_count=excluded.retry_count,
                retry_scope=excluded.retry_scope,
                escalation_level=excluded.escalation_level,
                instruction_path=excluded.instruction_path,
                result_path=excluded.result_path,
                started_at=excluded.started_at,
                finished_at=excluded.finished_at,
                last_error=excluded.last_error,
                updated_at=excluded.updated_at
            """,
            values,
        )
        self._conn.commit()

    def save_deployment_context(
        self,
        context: DeploymentContextModel,
        *,
        case_id: str,
        run_id: str,
    ) -> None:
        payload = context.to_dict()
        now = now_iso()
        context_id = f"{run_id}:deployment-context"
        verification_ready = payload.get("verification_ready", {})
        values = (
            context_id,
            case_id,
            run_id,
            int(payload.get("context_version", 1) or 1),
            payload.get("project_root", ""),
            payload.get("target_project_name", ""),
            payload.get("target_environment", ""),
            _json_dumps(payload.get("runtime_stack", {})),
            payload.get("deployment_status", "not_started"),
            payload.get("deployment_strategy", ""),
            payload.get("selected_entrypoint", ""),
            _json_dumps(payload.get("entrypoint_candidates", [])),
            payload.get("executed_entrypoint", ""),
            payload.get("listen_host", ""),
            payload.get("listen_port"),
            payload.get("base_url", ""),
            payload.get("pid"),
            payload.get("process_name", ""),
            _json_dumps(payload.get("dependencies", {})),
            _json_dumps(payload.get("auth", {})),
            _json_dumps(verification_ready if isinstance(verification_ready, dict) else {}),
            _json_dumps(payload.get("blocked_actions", [])),
            int(bool(payload.get("requires_manual_review", False))),
            int(bool(payload.get("environment_confirmed", False))),
            payload.get("environment_compatibility", ""),
            payload.get("build_status", ""),
            payload.get("run_status", ""),
            payload.get("healthcheck_status", ""),
            _json_dumps(payload.get("raw_evidence_locations", [])),
            _json_dumps(payload.get("risk_notes", [])),
            payload.get("failure_category", ""),
            payload.get("wrong_assumption", ""),
            payload.get("correction_action", ""),
            int(bool(payload.get("should_retry", False))),
            payload.get("deployment_subject_type", ""),
            payload.get("deploy_target_path", ""),
            payload.get("target_scope", ""),
            _json_dumps(payload.get("candidate_targets", [])),
            payload.get("recoverability_status", "unknown"),
            _json_dumps(payload.get("historical_evidence", {})),
            _json_dumps(payload.get("project_classification", {})),
            payload.get("subject_selection_reason", ""),
            now,
            now,
        )
        self._conn.execute(
            """
            INSERT INTO deployment_contexts (
                id, case_id, run_id, context_version, project_root,
                target_project_name, target_environment, runtime_stack_json,
                deployment_status, deployment_strategy, selected_entrypoint,
                entrypoint_candidates_json, executed_entrypoint, listen_host,
                listen_port, base_url, pid, process_name, dependencies_json,
                auth_json, verification_ready_json, blocked_actions_json,
                requires_manual_review, environment_confirmed,
                environment_compatibility, build_status, run_status,
                healthcheck_status, raw_evidence_locations_json, risk_notes_json,
                failure_category, wrong_assumption, correction_action, should_retry,
                deployment_subject_type, deploy_target_path, target_scope,
                candidate_targets_json, recoverability_status, historical_evidence_json,
                project_classification_json, subject_selection_reason,
                created_at, updated_at
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            ON CONFLICT(case_id, run_id) DO UPDATE SET
                context_version=excluded.context_version,
                project_root=excluded.project_root,
                target_project_name=excluded.target_project_name,
                target_environment=excluded.target_environment,
                runtime_stack_json=excluded.runtime_stack_json,
                deployment_status=excluded.deployment_status,
                deployment_strategy=excluded.deployment_strategy,
                selected_entrypoint=excluded.selected_entrypoint,
                entrypoint_candidates_json=excluded.entrypoint_candidates_json,
                executed_entrypoint=excluded.executed_entrypoint,
                listen_host=excluded.listen_host,
                listen_port=excluded.listen_port,
                base_url=excluded.base_url,
                pid=excluded.pid,
                process_name=excluded.process_name,
                dependencies_json=excluded.dependencies_json,
                auth_json=excluded.auth_json,
                verification_ready_json=excluded.verification_ready_json,
                blocked_actions_json=excluded.blocked_actions_json,
                requires_manual_review=excluded.requires_manual_review,
                environment_confirmed=excluded.environment_confirmed,
                environment_compatibility=excluded.environment_compatibility,
                build_status=excluded.build_status,
                run_status=excluded.run_status,
                healthcheck_status=excluded.healthcheck_status,
                raw_evidence_locations_json=excluded.raw_evidence_locations_json,
                risk_notes_json=excluded.risk_notes_json,
                failure_category=excluded.failure_category,
                wrong_assumption=excluded.wrong_assumption,
                correction_action=excluded.correction_action,
                should_retry=excluded.should_retry,
                deployment_subject_type=excluded.deployment_subject_type,
                deploy_target_path=excluded.deploy_target_path,
                target_scope=excluded.target_scope,
                candidate_targets_json=excluded.candidate_targets_json,
                recoverability_status=excluded.recoverability_status,
                historical_evidence_json=excluded.historical_evidence_json,
                project_classification_json=excluded.project_classification_json,
                subject_selection_reason=excluded.subject_selection_reason,
                updated_at=excluded.updated_at
            """,
            values,
        )
        self._conn.commit()

    def save_validation_result(
        self,
        result: ResultModel,
        *,
        case_id: str,
        run_id: str,
    ) -> None:
        payload = result.to_dict()
        now = now_iso()
        result_id = f"{run_id}:validation-result"
        values = (
            result_id,
            case_id,
            run_id,
            payload.get("task_id", ""),
            payload.get("status", ""),
            payload.get("summary", ""),
            _json_dumps(payload.get("findings", [])),
            _json_dumps(payload.get("evidence", [])),
            payload.get("failure_reason", ""),
            payload.get("deploy_failure_category", ""),
            payload.get("verdict", ""),
            payload.get("access_type", ""),
            payload.get("suggested_next_action", ""),
            _json_dumps(payload.get("output_files", [])),
            payload.get("confidence"),
            now,
            now,
        )
        self._conn.execute(
            """
            INSERT INTO validation_results (
                id, case_id, run_id, task_id, status, summary, findings_json,
                evidence_json, failure_reason, deploy_failure_category, verdict,
                access_type, suggested_next_action, output_files_json, confidence,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(case_id, run_id) DO UPDATE SET
                task_id=excluded.task_id,
                status=excluded.status,
                summary=excluded.summary,
                findings_json=excluded.findings_json,
                evidence_json=excluded.evidence_json,
                failure_reason=excluded.failure_reason,
                deploy_failure_category=excluded.deploy_failure_category,
                verdict=excluded.verdict,
                access_type=excluded.access_type,
                suggested_next_action=excluded.suggested_next_action,
                output_files_json=excluded.output_files_json,
                confidence=excluded.confidence,
                updated_at=excluded.updated_at
            """,
            values,
        )
        self._conn.commit()

    def record_state_transition(
        self,
        *,
        case_id: str,
        from_state: str,
        to_state: str,
        reason: str = "",
        trigger_source: str = "orchestrator",
        trigger_ref: str = "",
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO state_transitions (
                id, case_id, from_state, to_state, reason, trigger_source,
                trigger_ref, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                case_id,
                from_state,
                to_state,
                reason,
                trigger_source,
                trigger_ref,
                now_iso(),
            ),
        )
        self._conn.commit()

    def record_tool_invocation(
        self,
        *,
        tool_name: str,
        status: str,
        request_payload: dict[str, Any] | None = None,
        response_summary: str = "",
        case_id: str | None = None,
        run_id: str | None = None,
    ) -> None:
        now = now_iso()
        self._conn.execute(
            """
            INSERT INTO tool_invocations (
                id, case_id, run_id, tool_name, request_payload_json,
                response_summary, status, started_at, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                case_id,
                run_id,
                tool_name,
                _json_dumps(request_payload or {}),
                response_summary,
                status,
                now,
                now,
            ),
        )
        self._conn.commit()

    # ------------------------------------------------------------------ reads

    def get_case_dict(self, case_id: str) -> dict | None:
        """Return the raw cases row as a dict, or ``None`` if not found."""
        row = self._conn.execute(
            "SELECT * FROM cases WHERE case_id = ?", (case_id,)
        ).fetchone()
        return dict(row) if row is not None else None

    def get_run_dict(self, run_id: str) -> dict | None:
        """Return the raw runs row as a dict, or ``None`` if not found."""
        row = self._conn.execute(
            "SELECT * FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        return dict(row) if row is not None else None

    def get_latest_run_dict_for_case(self, case_id: str) -> dict | None:
        """Return the most recently created run for *case_id* as a dict."""
        row = self._conn.execute(
            "SELECT * FROM runs WHERE case_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (case_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def get_deployment_context_dict(self, case_id: str, run_id: str) -> dict | None:
        """Return the deployment_context row as a dict, or ``None``."""
        row = self._conn.execute(
            "SELECT * FROM deployment_contexts WHERE case_id = ? AND run_id = ?",
            (case_id, run_id),
        ).fetchone()
        return dict(row) if row is not None else None

    # ------------------------------------------------------------------

    def _configure_connection(self) -> None:
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.execute("PRAGMA synchronous = NORMAL")

    def _initialize_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cases (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL UNIQUE,
                normalized_claim TEXT NOT NULL DEFAULT '',
                boundary_type TEXT NOT NULL DEFAULT '',
                preconditions_json TEXT NOT NULL DEFAULT '[]',
                success_signals_json TEXT NOT NULL DEFAULT '[]',
                validation_mode TEXT NOT NULL DEFAULT '',
                safety_level TEXT NOT NULL DEFAULT '',
                state TEXT NOT NULL DEFAULT 'new',
                verdict TEXT NOT NULL DEFAULT 'unknown',
                value_rating TEXT NOT NULL DEFAULT '',
                notes_json TEXT NOT NULL DEFAULT '[]',
                retry_count INTEGER NOT NULL DEFAULT 0,
                escalation_level TEXT NOT NULL DEFAULT '',
                deploy_failure_category TEXT NOT NULL DEFAULT '',
                access_type TEXT NOT NULL DEFAULT '',
                source_materials_json TEXT NOT NULL DEFAULT '[]',
                last_result_status TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL UNIQUE,
                case_id TEXT NOT NULL,
                task_id TEXT NOT NULL DEFAULT '',
                phase TEXT NOT NULL DEFAULT '',
                task_type TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                retry_count INTEGER NOT NULL DEFAULT 0,
                retry_scope TEXT NOT NULL DEFAULT '',
                escalation_level TEXT NOT NULL DEFAULT '',
                instruction_path TEXT NOT NULL DEFAULT '',
                result_path TEXT NOT NULL DEFAULT '',
                started_at TEXT NOT NULL DEFAULT '',
                finished_at TEXT NOT NULL DEFAULT '',
                last_error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (case_id) REFERENCES cases(id)
            );

            CREATE TABLE IF NOT EXISTS deployment_contexts (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                context_version INTEGER NOT NULL DEFAULT 1,
                project_root TEXT NOT NULL DEFAULT '',
                target_project_name TEXT NOT NULL DEFAULT '',
                target_environment TEXT NOT NULL DEFAULT '',
                runtime_stack_json TEXT NOT NULL DEFAULT '{}',
                deployment_status TEXT NOT NULL DEFAULT 'not_started',
                deployment_strategy TEXT NOT NULL DEFAULT '',
                selected_entrypoint TEXT NOT NULL DEFAULT '',
                entrypoint_candidates_json TEXT NOT NULL DEFAULT '[]',
                executed_entrypoint TEXT NOT NULL DEFAULT '',
                listen_host TEXT NOT NULL DEFAULT '',
                listen_port INTEGER,
                base_url TEXT NOT NULL DEFAULT '',
                pid INTEGER,
                process_name TEXT NOT NULL DEFAULT '',
                dependencies_json TEXT NOT NULL DEFAULT '{}',
                auth_json TEXT NOT NULL DEFAULT '{}',
                verification_ready_json TEXT NOT NULL DEFAULT '{}',
                blocked_actions_json TEXT NOT NULL DEFAULT '[]',
                requires_manual_review INTEGER NOT NULL DEFAULT 0,
                environment_confirmed INTEGER NOT NULL DEFAULT 0,
                environment_compatibility TEXT NOT NULL DEFAULT 'unknown',
                build_status TEXT NOT NULL DEFAULT 'not_started',
                run_status TEXT NOT NULL DEFAULT 'not_started',
                healthcheck_status TEXT NOT NULL DEFAULT 'not_started',
                raw_evidence_locations_json TEXT NOT NULL DEFAULT '[]',
                risk_notes_json TEXT NOT NULL DEFAULT '[]',
                failure_category TEXT NOT NULL DEFAULT '',
                wrong_assumption TEXT NOT NULL DEFAULT '',
                correction_action TEXT NOT NULL DEFAULT '',
                should_retry INTEGER NOT NULL DEFAULT 0,
                deployment_subject_type TEXT NOT NULL DEFAULT '',
                deploy_target_path TEXT NOT NULL DEFAULT '',
                target_scope TEXT NOT NULL DEFAULT '',
                candidate_targets_json TEXT NOT NULL DEFAULT '[]',
                recoverability_status TEXT NOT NULL DEFAULT 'unknown',
                historical_evidence_json TEXT NOT NULL DEFAULT '{}',
                project_classification_json TEXT NOT NULL DEFAULT '{}',
                subject_selection_reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(case_id, run_id)
            );

            CREATE TABLE IF NOT EXISTS validation_results (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                task_id TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT '',
                summary TEXT NOT NULL DEFAULT '',
                findings_json TEXT NOT NULL DEFAULT '[]',
                evidence_json TEXT NOT NULL DEFAULT '[]',
                failure_reason TEXT NOT NULL DEFAULT '',
                deploy_failure_category TEXT NOT NULL DEFAULT '',
                verdict TEXT NOT NULL DEFAULT '',
                access_type TEXT NOT NULL DEFAULT '',
                suggested_next_action TEXT NOT NULL DEFAULT '',
                output_files_json TEXT NOT NULL DEFAULT '[]',
                confidence REAL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(case_id, run_id)
            );

            CREATE TABLE IF NOT EXISTS artifacts (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                run_id TEXT,
                artifact_type TEXT NOT NULL,
                storage_type TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                file_name TEXT NOT NULL,
                mime_type TEXT,
                size_bytes INTEGER,
                hash TEXT,
                description TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS state_transitions (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                from_state TEXT,
                to_state TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                trigger_source TEXT NOT NULL DEFAULT 'orchestrator',
                trigger_ref TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tool_invocations (
                id TEXT PRIMARY KEY,
                case_id TEXT,
                run_id TEXT,
                tool_name TEXT NOT NULL,
                request_payload_json TEXT NOT NULL DEFAULT '{}',
                response_summary TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT '',
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                CHECK (case_id IS NOT NULL OR run_id IS NOT NULL)
            );

            CREATE INDEX IF NOT EXISTS idx_runs_case_id ON runs(case_id);
            CREATE INDEX IF NOT EXISTS idx_runs_phase_status ON runs(phase, status);
            CREATE INDEX IF NOT EXISTS idx_deployment_contexts_case_id ON deployment_contexts(case_id);
            CREATE INDEX IF NOT EXISTS idx_deployment_contexts_run_id ON deployment_contexts(run_id);
            CREATE INDEX IF NOT EXISTS idx_validation_results_case_id ON validation_results(case_id);
            CREATE INDEX IF NOT EXISTS idx_validation_results_run_id ON validation_results(run_id);
            CREATE INDEX IF NOT EXISTS idx_artifacts_case_id ON artifacts(case_id);
            CREATE INDEX IF NOT EXISTS idx_state_transitions_case_id ON state_transitions(case_id);
            CREATE INDEX IF NOT EXISTS idx_tool_invocations_case_run ON tool_invocations(case_id, run_id);

            CREATE TABLE IF NOT EXISTS projects (
                project_id TEXT PRIMARY KEY,
                project_root TEXT NOT NULL,
                project_name TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT '',
                build_system TEXT NOT NULL DEFAULT '',
                artifact_kind TEXT NOT NULL DEFAULT '',
                project_role TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS project_environment_snapshots (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                probe_result_json TEXT NOT NULL DEFAULT '{}',
                probe_time TEXT NOT NULL,
                probe_confidence TEXT NOT NULL DEFAULT '',
                environment_summary TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (project_id) REFERENCES projects(project_id)
            );

            CREATE TABLE IF NOT EXISTS project_deployment_profiles (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL UNIQUE,
                deploy_target_candidates_json TEXT NOT NULL DEFAULT '[]',
                preferred_deploy_target TEXT NOT NULL DEFAULT '',
                known_entrypoints_json TEXT NOT NULL DEFAULT '[]',
                known_artifacts_json TEXT NOT NULL DEFAULT '[]',
                known_ports_json TEXT NOT NULL DEFAULT '[]',
                known_base_urls_json TEXT NOT NULL DEFAULT '[]',
                last_success_build_time TEXT NOT NULL DEFAULT '',
                last_success_deploy_time TEXT NOT NULL DEFAULT '',
                last_success_validate_time TEXT NOT NULL DEFAULT '',
                recent_failure_reason TEXT NOT NULL DEFAULT '',
                is_recoverable INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(project_id)
            );

            CREATE INDEX IF NOT EXISTS idx_project_environment_snapshots_project_id ON project_environment_snapshots(project_id);

            """
        )
        self._conn.commit()

        # Schema migrations for backward compatibility
        new_columns = [
            ("deployment_subject_type", "TEXT NOT NULL DEFAULT ''"),
            ("deploy_target_path", "TEXT NOT NULL DEFAULT ''"),
            ("target_scope", "TEXT NOT NULL DEFAULT ''"),
            ("candidate_targets_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("recoverability_status", "TEXT NOT NULL DEFAULT 'unknown'"),
            ("historical_evidence_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("project_classification_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("subject_selection_reason", "TEXT NOT NULL DEFAULT ''")
        ]
        for col_name, col_def in new_columns:
            try:
                self._conn.execute(f"ALTER TABLE deployment_contexts ADD COLUMN {col_name} {col_def}")
            except sqlite3.OperationalError:
                pass # Column exists
        self._conn.commit()


def get_default_store() -> SQLiteRuntimeStore:
    global _DEFAULT_STORE
    with _DEFAULT_STORE_LOCK:
        if _DEFAULT_STORE is None or _DEFAULT_STORE._closed:
            _DEFAULT_STORE = SQLiteRuntimeStore()
        return _DEFAULT_STORE


def mirror_workspace_snapshot(
    workspace: WorkspacePaths,
    case: CaseModel,
    run: RunModel,
    *,
    db_path: str | Path | None = None,
) -> None:
    if db_path is not None:
        with SQLiteRuntimeStore(db_path) as store:
            store.mirror_workspace_snapshot(workspace, case, run)
        return
    get_default_store().mirror_workspace_snapshot(workspace, case, run)


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


atexit.register(lambda: _DEFAULT_STORE.close() if _DEFAULT_STORE is not None else None)

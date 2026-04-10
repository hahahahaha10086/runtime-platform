from __future__ import annotations

import sqlite3

from .. import config
from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..services.sqlite_store import SQLiteRuntimeStore
from ..services.persistence import (
    save_case,
    save_deployment_context,
    save_result,
    save_run,
)
from ..services.workspace import (
    ensure_workspace,
)


def test_initialize_creates_schema(tmp_path):
    db_path = tmp_path / "runtime.db"
    store = SQLiteRuntimeStore(db_path)
    try:
        assert db_path.exists()
        with sqlite3.connect(db_path) as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        assert {"cases", "runs", "deployment_contexts", "validation_results"}.issubset(
            tables
        )
    finally:
        store.close()


def test_mirror_workspace_snapshot_persists_core_state(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT_WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(config, "WORKSPACE_TEMPLATE_DIR", tmp_path / "template")
    (tmp_path / "template").mkdir()

    workspace = ensure_workspace("CASE-SQLITE-0001")
    case = CaseModel(
        case_id="CASE-SQLITE-0001",
        normalized_claim="Test claim",
        boundary_type="execution",
        state="testing",
        verdict="likely",
        notes=["note-1"],
        source_materials=["doc-a"],
    )
    run = RunModel(
        run_id="run-sqlite-0001",
        case_id=case.case_id,
        task_id="validate-blackbox-verification-001",
        phase="validate",
        task_type="blackbox-verification",
        status="waiting_for_agent",
    )
    context = DeploymentContextModel(
        project_root=str(tmp_path / "target"),
        target_project_name="demo-app",
        environment_confirmed=True,
        target_environment="local",
        environment_compatibility="compatible",
        deployment_status="ready",
        deployment_strategy="direct-command",
        selected_entrypoint="python app.py",
        entrypoint_candidates=["python app.py", "uvicorn app:app"],
        blocked_actions=["destructive_validation"],
        requires_manual_review=False,
        executed_entrypoint="python app.py",
        listen_host="127.0.0.1",
        listen_port=8000,
        base_url="http://127.0.0.1:8000",
        runtime_stack={"language": "python", "framework": "fastapi"},
        dependencies={"database": [{"type": "sqlite", "status": "ready"}]},
        auth={"has_auth": False},
        verification_ready={"can_verify": True, "reachable": True},
        build_status="success",
        run_status="success",
        healthcheck_status="success",
        raw_evidence_locations=["evidence/deploy.log"],
        risk_notes=["seed data required"],
    )
    result = ResultModel(
        task_id=run.task_id,
        status="succeeded",
        summary="ok",
        findings=[{"type": "observation", "key": "signal", "value": "observed"}],
        evidence=[{"type": "log", "path": "evidence/validate.log"}],
        suggested_next_action="terminate_case",
        output_files=["evidence/validate.log"],
        confidence=0.95,
    )

    save_case(workspace.case_file, case)
    save_run(workspace.run_file, run)
    save_deployment_context(workspace.deployment_context_file, context)
    save_result(workspace.result_file, result)

    store = SQLiteRuntimeStore(tmp_path / "runtime.db")
    try:
        store.mirror_workspace_snapshot(workspace, case, run)
        with sqlite3.connect(store.db_path) as conn:
            case_row = conn.execute(
                "SELECT normalized_claim, state, verdict, notes_json FROM cases WHERE case_id=?",
                (case.case_id,),
            ).fetchone()
            run_row = conn.execute(
                "SELECT task_id, phase, status FROM runs WHERE id=?",
                (run.run_id,),
            ).fetchone()
            context_row = conn.execute(
                """
                SELECT project_root, deployment_status, base_url, listen_port,
                       environment_confirmed, build_status, run_status
                FROM deployment_contexts
                WHERE case_id=? AND run_id=?
                """,
                (case.case_id, run.run_id),
            ).fetchone()
            result_row = conn.execute(
                "SELECT task_id, status, suggested_next_action FROM validation_results WHERE case_id=? AND run_id=?",
                (case.case_id, run.run_id),
            ).fetchone()

        assert case_row[0] == "Test claim"
        assert case_row[1] == "testing"
        assert case_row[2] == "likely"
        assert run_row[0] == run.task_id
        assert run_row[1] == "validate"
        assert run_row[2] == "waiting_for_agent"
        assert context_row[0] == str(tmp_path / "target")
        assert context_row[1] == "ready"
        assert context_row[2] == "http://127.0.0.1:8000"
        assert context_row[3] == 8000
        assert context_row[4] == 1
        assert context_row[5] == "success"
        assert context_row[6] == "success"
        assert result_row[0] == run.task_id
        assert result_row[1] == "succeeded"
        assert result_row[2] == "terminate_case"
    finally:
        store.close()

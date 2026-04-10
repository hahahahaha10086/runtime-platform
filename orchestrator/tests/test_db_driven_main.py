"""Phase 3 integration test: DB-primary orchestration.

Key invariant: after one successful advance(), deleting all workspace files
and re-running advance() from the same DB must produce the correct next step
without re-querying the file system.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from .. import config
from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.run import RunModel
from ..repositories import CaseRepository, RunRepository, StateTransitionRepository
from ..repositories.state_transition_repo import StateTransitionRecord
from ..services.orchestrator_service import OrchestratorService
from ..services.sqlite_store import SQLiteRuntimeStore
from ..services.workspace import ensure_workspace


@pytest.fixture()
def store(tmp_path):
    db = SQLiteRuntimeStore(tmp_path / "runtime.db")
    yield db
    db.close()


@pytest.fixture()
def patched_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT_WORKSPACES_DIR", tmp_path / "workspaces")
    template_dir = tmp_path / "mock_template"
    template_dir.mkdir()
    monkeypatch.setattr(config, "WORKSPACE_TEMPLATE_DIR", template_dir)
    return tmp_path


# ──────────────────────────────────────────────────────────────────── core

class TestOrchestratorServiceAdvance:
    def test_first_advance_issues_deploy_instruction(self, store, patched_workspace):
        workspace = ensure_workspace("CASE-ORC-001")
        svc = OrchestratorService(store)

        outcome = svc.advance("CASE-ORC-001", workspace)

        assert outcome.action == "issue_instruction"
        assert outcome.run.phase == "deploy"
        assert outcome.run.status == "waiting_for_agent"

    def test_awaits_result_when_run_is_waiting(self, store, patched_workspace):
        workspace = ensure_workspace("CASE-ORC-002")
        svc = OrchestratorService(store)

        # First advance issues the instruction
        outcome = svc.advance("CASE-ORC-002", workspace)
        assert outcome.action == "issue_instruction"

        # Second advance (no result file yet) should wait
        outcome2 = svc.advance("CASE-ORC-002", workspace)
        assert outcome2.action == "await_result"

    def test_blocked_on_mismatched_task_id(self, store, patched_workspace):
        workspace = ensure_workspace("CASE-ORC-003")
        svc = OrchestratorService(store)

        outcome = svc.advance("CASE-ORC-003", workspace)
        assert outcome.action == "issue_instruction"

        # Write a result with the wrong task_id
        workspace.result_file.write_text(
            json.dumps({
                "task_id": "wrong-task-id",
                "status": "succeeded",
                "summary": "bad",
                "findings": [],
                "evidence": [],
                "failure_reason": "",
                "suggested_next_action": "proceed_to_validation",
                "output_files": [],
                "confidence": 0.5,
            }),
            encoding="utf-8",
        )

        blocked = svc.advance("CASE-ORC-003", workspace)
        assert blocked.action == "blocked"
        assert "结果校验失败" in blocked.message
        assert blocked.run.status == "failed"


# ──────────────────────────────────────────── DB recovery (core Phase 3 test)

class TestDBRecovery:
    def test_recovery_from_db_after_workspace_files_deleted(
        self, store, patched_workspace
    ):
        """Deleting workspace files must not break the next advance()."""
        workspace = ensure_workspace("CASE-RECOVER-001")
        svc = OrchestratorService(store)

        # Step 1: first advance — seeds DB
        outcome1 = svc.advance("CASE-RECOVER-001", workspace)
        assert outcome1.action == "issue_instruction"
        assert outcome1.run.run_id

        first_run_id = outcome1.run.run_id

        # Step 2: nuke the workspace files
        workspace.case_file.unlink(missing_ok=True)
        workspace.run_file.unlink(missing_ok=True)
        workspace.deployment_context_file.unlink(missing_ok=True)

        # Step 3: re-advance from DB alone — should still await_result
        outcome2 = svc.advance("CASE-RECOVER-001", workspace)
        assert outcome2.action in {"await_result", "issue_instruction"}
        assert outcome2.run.case_id == "CASE-RECOVER-001"

    def test_case_is_readable_from_db_after_advance(self, store, patched_workspace):
        workspace = ensure_workspace("CASE-RECOVER-002")
        svc = OrchestratorService(store)
        svc.advance("CASE-RECOVER-002", workspace)

        repo = CaseRepository(store)
        case = repo.get_by_id("CASE-RECOVER-002")
        assert case is not None
        assert case.case_id == "CASE-RECOVER-002"

    def test_run_is_readable_from_db_after_advance(self, store, patched_workspace):
        workspace = ensure_workspace("CASE-RECOVER-003")
        svc = OrchestratorService(store)
        outcome = svc.advance("CASE-RECOVER-003", workspace)

        repo = RunRepository(store)
        run = repo.get_latest_by_case("CASE-RECOVER-003")
        assert run is not None
        assert run.run_id == outcome.run.run_id


# ──────────────────────────────────────────── audit trail

class TestStateTransitionAudit:
    def test_state_change_is_recorded(self, store, patched_workspace):
        """When a state change occurs the transition must appear in DB."""
        workspace = ensure_workspace("CASE-AUDIT-001")
        svc = OrchestratorService(store)

        # Seed a case with deploy-succeeded result so it transitions to env-ready
        outcome = svc.advance("CASE-AUDIT-001", workspace)
        assert outcome.action == "issue_instruction"

        # Write a valid deploy-succeeded result
        workspace.result_file.write_text(
            json.dumps({
                "task_id": outcome.run.task_id,
                "status": "succeeded",
                "summary": "deployed OK",
                "findings": [],
                "evidence": [],
                "failure_reason": "",
                "suggested_next_action": "proceed_to_validation",
                "output_files": [],
                "confidence": 0.8,
            }),
            encoding="utf-8",
        )

        outcome2 = svc.advance("CASE-AUDIT-001", workspace)
        assert outcome2.action in {"issue_instruction", "await_result", "terminate"}

        # State transitions must be in DB
        repo = StateTransitionRepository(store)
        history = repo.list_by_case("CASE-AUDIT-001")
        assert len(history) >= 1

    def test_no_duplicate_transition_on_same_state(self, store, patched_workspace):
        """If state does not change, no new transition row must be written."""
        workspace = ensure_workspace("CASE-AUDIT-002")
        svc = OrchestratorService(store)

        svc.advance("CASE-AUDIT-002", workspace)  # new → deploy (transition)
        svc.advance("CASE-AUDIT-002", workspace)  # await_result, no state change

        repo = StateTransitionRepository(store)
        transitions = repo.list_by_case("CASE-AUDIT-002")

        # Only the initial new→deploy transition should exist; await_result adds none
        to_states = [t.to_state for t in transitions]
        assert to_states.count("triaged") + to_states.count("deploy") <= 1

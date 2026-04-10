"""Service layer unit tests.

Each test uses an in-memory SQLite store for isolation.
Tests verify business rules, not just CRUD — i.e., error conditions,
ownership enforcement, state transition audit trails, etc.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..services.artifact_service import ArtifactService
from ..storage.local_fs import LocalFSArtifactStore
from ..services.case_service import (
    CaseAlreadyExistsError,
    CaseNotFoundError,
    CaseService,
    InvalidStateTransitionError,
)
from ..services.deployment_context_service import (
    ContextNotFoundError,
    DeploymentContextService,
    RunMismatchError,
)
from ..services.run_service import RunNotFoundError, RunService
from ..services.sqlite_store import SQLiteRuntimeStore
from ..services.validation_result_service import (
    ResultNotFoundError,
    ResultOwnershipError,
    ValidationResultService,
)


@pytest.fixture()
def store(tmp_path):
    db = SQLiteRuntimeStore(tmp_path / "test.db")
    yield db
    db.close()


def _seed_case(store, case_id="CASE-001", state="new") -> CaseModel:
    svc = CaseService(store)
    case = svc.create(case_id, normalized_claim="test claim")
    if state != "new":
        svc.update_state(case_id, state)
    return svc.get(case_id)


def _seed_run(store, case_id="CASE-001", run_id="run-0001", phase="deploy") -> RunModel:
    run = RunModel(run_id=run_id, case_id=case_id, phase=phase, task_id=f"{phase}-task-001")
    from ..repositories.run_repo import RunRepository
    RunRepository(store).upsert(run)
    return run


# ========================================================================== CaseService

class TestCaseService:
    def test_create_returns_model(self, store):
        svc = CaseService(store)
        case = svc.create("CASE-A", normalized_claim="RCE via JNDI")
        assert case.case_id == "CASE-A"
        assert case.normalized_claim == "RCE via JNDI"
        assert case.state == "new"

    def test_create_raises_on_duplicate(self, store):
        svc = CaseService(store)
        svc.create("CASE-DUP")
        with pytest.raises(CaseAlreadyExistsError):
            svc.create("CASE-DUP")

    def test_get_or_create_is_idempotent(self, store):
        svc = CaseService(store)
        a = svc.get_or_create("CASE-GC", normalized_claim="first")
        b = svc.get_or_create("CASE-GC", normalized_claim="second")
        assert a.case_id == b.case_id
        assert b.normalized_claim == "first"  # original wins

    def test_get_raises_for_missing(self, store):
        with pytest.raises(CaseNotFoundError):
            CaseService(store).get("NONEXISTENT")

    def test_update_state_records_transition(self, store):
        svc = CaseService(store)
        svc.create("CASE-ST")
        updated = svc.update_state("CASE-ST", "triaged", reason="initial triage")
        assert updated.state == "triaged"

        # Verify audit record was written
        rows = store._conn.execute(
            "SELECT * FROM state_transitions WHERE case_id = 'CASE-ST'"
        ).fetchall()
        assert len(rows) == 1
        assert rows[0]["from_state"] == "new"
        assert rows[0]["to_state"] == "triaged"
        assert rows[0]["reason"] == "initial triage"

    def test_update_state_same_state_is_noop(self, store):
        svc = CaseService(store)
        svc.create("CASE-NOOP")
        svc.update_state("CASE-NOOP", "new")  # same state, should not raise

        rows = store._conn.execute(
            "SELECT * FROM state_transitions WHERE case_id = 'CASE-NOOP'"
        ).fetchall()
        assert len(rows) == 0  # no audit record for no-op

    def test_update_state_rejects_invalid_state(self, store):
        svc = CaseService(store)
        svc.create("CASE-INV")
        with pytest.raises(InvalidStateTransitionError):
            svc.update_state("CASE-INV", "invalid-state")

    def test_is_terminal(self, store):
        svc = CaseService(store)
        svc.create("CASE-T1")
        svc.update_state("CASE-T1", "confirmed")
        assert svc.is_terminal("CASE-T1") is True

        svc.create("CASE-T2")
        assert svc.is_terminal("CASE-T2") is False

    def test_increment_retry(self, store):
        svc = CaseService(store)
        svc.create("CASE-RETRY")
        updated = svc.increment_retry("CASE-RETRY")
        assert updated.retry_count == 1
        updated2 = svc.increment_retry("CASE-RETRY")
        assert updated2.retry_count == 2

    def test_list_by_state(self, store):
        svc = CaseService(store)
        svc.create("CASE-LS1")
        svc.create("CASE-LS2")
        svc.update_state("CASE-LS2", "triaged")

        new_cases = svc.list_by_state("new")
        assert any(c.case_id == "CASE-LS1" for c in new_cases)
        assert all(c.case_id != "CASE-LS2" for c in new_cases)


# ========================================================================== RunService

class TestRunService:
    def test_create_deploy_run(self, store):
        case = _seed_case(store, "CASE-R1")
        svc = RunService(store)
        run = svc.create_deploy_run(case)
        assert run.phase == "deploy"
        assert run.case_id == "CASE-R1"
        assert run.status == "pending"

    def test_mark_waiting(self, store):
        _seed_case(store, "CASE-R2")
        _seed_run(store, "CASE-R2", "run-r2")
        svc = RunService(store)
        updated = svc.mark_waiting("run-r2")
        assert updated.status == "waiting_for_agent"

    def test_mark_failed_records_error(self, store):
        _seed_case(store, "CASE-R3")
        _seed_run(store, "CASE-R3", "run-r3")
        svc = RunService(store)
        updated = svc.mark_failed("run-r3", "task_id mismatch")
        assert updated.status == "failed"
        assert "mismatch" in updated.last_error
        assert updated.finished_at

    def test_get_raises_for_missing_run(self, store):
        with pytest.raises(RunNotFoundError):
            RunService(store).get("ghost-run-id")

    def test_get_latest_returns_most_recent(self, store):
        _seed_case(store, "CASE-R4")
        _seed_run(store, "CASE-R4", "run-r4a", "deploy")
        _seed_run(store, "CASE-R4", "run-r4b", "validate")
        svc = RunService(store)
        latest = svc.get_latest("CASE-R4")
        assert latest is not None
        assert latest.run_id == "run-r4b"


# ========================================================================== DeploymentContextService

class TestDeploymentContextService:
    def _ctx(self, **overrides) -> dict:
        base = {
            "project_root": "/srv/app",
            "deployment_status": "ready",
            "base_url": "http://127.0.0.1:8080",
            "listen_port": 8080,
            "environment_confirmed": True,
            "build_status": "success",
            "run_status": "success",
            "healthcheck_status": "success",
            "verification_ready": {"can_verify": True},
        }
        base.update(overrides)
        return base

    def test_submit_and_get(self, store):
        _seed_case(store, "CASE-DC1")
        _seed_run(store, "CASE-DC1", "run-dc1")
        svc = DeploymentContextService(store)
        model = svc.submit("CASE-DC1", "run-dc1", self._ctx())
        assert model.deployment_status == "ready"

        fetched = svc.get("CASE-DC1", "run-dc1")
        assert fetched.base_url == "http://127.0.0.1:8080"

    def test_submit_rejects_run_mismatch(self, store):
        _seed_case(store, "CASE-DC2")
        _seed_case(store, "CASE-DC3")
        _seed_run(store, "CASE-DC2", "run-wrong")
        svc = DeploymentContextService(store)
        with pytest.raises(RunMismatchError):
            svc.submit("CASE-DC3", "run-wrong", self._ctx())

    def test_is_ready_for_validation(self, store):
        _seed_case(store, "CASE-DC4")
        _seed_run(store, "CASE-DC4", "run-dc4")
        svc = DeploymentContextService(store)
        assert svc.is_ready_for_validation("CASE-DC4", "run-dc4") is False

        svc.submit("CASE-DC4", "run-dc4", self._ctx())
        assert svc.is_ready_for_validation("CASE-DC4", "run-dc4") is True

    def test_get_raises_for_missing(self, store):
        with pytest.raises(ContextNotFoundError):
            DeploymentContextService(store).get("GHOST", "run-0")

    def test_validation_prerequisites_structure(self, store):
        _seed_case(store, "CASE-DC5")
        _seed_run(store, "CASE-DC5", "run-dc5")
        svc = DeploymentContextService(store)
        svc.submit("CASE-DC5", "run-dc5", self._ctx())
        prereqs = svc.validation_prerequisites("CASE-DC5", "run-dc5")
        assert prereqs["ready"] is True
        assert prereqs["deployment_status"] == "ready"
        assert "base_url" in prereqs

    def test_validation_prerequisites_waiting_for_recovery(self, store):
        _seed_case(store, "CASE-DC6")
        _seed_run(store, "CASE-DC6", "run-dc6")
        svc = DeploymentContextService(store)
        svc.submit(
            "CASE-DC6",
            "run-dc6",
            self._ctx(
                deployment_status="blocked",
                build_status="success",
                run_status="not_started",
                recoverability_status="stopped-but-recoverable",
                verification_ready={"can_verify": False},
            ),
        )
        prereqs = svc.validation_prerequisites("CASE-DC6", "run-dc6")
        assert prereqs["ready"] is False
        assert prereqs["reason_code"] == "waiting-for-recovery"

    def test_validation_prerequisites_waiting_for_target_selection(self, store):
        _seed_case(store, "CASE-DC7")
        _seed_run(store, "CASE-DC7", "run-dc7")
        svc = DeploymentContextService(store)
        svc.submit(
            "CASE-DC7",
            "run-dc7",
            self._ctx(
                deployment_status="blocked",
                build_status="not_run",
                run_status="not_started",
                failure_category="target-mismatch",
                candidate_targets=[{"path": "/srv/app/example", "type": "submodule-service"}],
                verification_ready={"can_verify": False},
            ),
        )
        prereqs = svc.validation_prerequisites("CASE-DC7", "run-dc7")
        assert prereqs["ready"] is False
        assert prereqs["reason_code"] == "waiting-for-target-selection"


# ========================================================================== ValidationResultService

class TestValidationResultService:
    def _result(self, task_id="t-001", verdict="confirmed", **kw) -> dict:
        base = {
            "task_id": task_id,
            "status": "succeeded",
            "summary": "RCE confirmed",
            "findings": [{"type": "rce"}],
            "evidence": [{"log": "evidence/deploy.log"}],
            "failure_reason": "",
            "suggested_next_action": "terminate_case",
            "verdict": verdict,
            "confidence": 0.95,
            "output_files": ["evidence/poc.py"],
        }
        base.update(kw)
        return base

    def test_submit_and_get(self, store):
        _seed_case(store, "CASE-VR1")
        _seed_run(store, "CASE-VR1", "run-vr1")
        svc = ValidationResultService(store)
        model = svc.submit("CASE-VR1", "run-vr1", self._result())
        assert model.verdict == "confirmed"

        fetched = svc.get("CASE-VR1", "run-vr1")
        assert fetched.confidence == pytest.approx(0.95)

    def test_submit_rejects_ownership_violation(self, store):
        _seed_case(store, "CASE-VR2")
        _seed_case(store, "CASE-VR3")
        _seed_run(store, "CASE-VR2", "run-wr")
        svc = ValidationResultService(store)
        with pytest.raises(ResultOwnershipError):
            svc.submit("CASE-VR3", "run-wr", self._result())

    def test_get_raises_for_missing(self, store):
        with pytest.raises(ResultNotFoundError):
            ValidationResultService(store).get("GHOST", "run-0")

    def test_extract_verdict(self, store):
        _seed_case(store, "CASE-VR4")
        _seed_run(store, "CASE-VR4", "run-vr4")
        svc = ValidationResultService(store)
        svc.submit("CASE-VR4", "run-vr4", self._result(verdict="confirmed"))
        verdict = svc.extract_verdict("CASE-VR4", "run-vr4")
        assert verdict["verdict"] == "confirmed"
        assert verdict["outcome_label"] == "validation passed"
        assert verdict["suggested_next_action"] == "terminate_case"

    def test_submit_writes_tool_invocation(self, store):
        _seed_case(store, "CASE-VR5")
        _seed_run(store, "CASE-VR5", "run-vr5")
        svc = ValidationResultService(store)
        svc.submit("CASE-VR5", "run-vr5", self._result())

        rows = store._conn.execute(
            "SELECT * FROM tool_invocations WHERE case_id = 'CASE-VR5'"
        ).fetchall()
        assert len(rows) == 1
        assert rows[0]["tool_name"] == "submit_validation_result"
        assert rows[0]["status"] == "success"


# ========================================================================== ArtifactService

class TestArtifactService:
    def test_register_and_list(self, store):
        _seed_case(store, "CASE-ART1")
        svc = ArtifactService(store)

        aid = svc.register(
            "CASE-ART1", "deploy_log",
            "/workspaces/CASE-ART1/evidence/deploy.log",
            "deploy.log",
            description="Deploy stdout",
        )
        assert aid  # non-empty uuid

        artifacts = svc.list_for_case("CASE-ART1")
        assert len(artifacts) == 1
        assert artifacts[0]["file_name"] == "deploy.log"
        assert artifacts[0]["artifact_type"] == "deploy_log"

    def test_register_from_path(self, store, tmp_path):
        _seed_case(store, "CASE-ART2")
        svc = ArtifactService(store)

        evidence_file = tmp_path / "poc.py"
        evidence_file.write_text("print('poc')", encoding="utf-8")

        aid = svc.register_from_path("CASE-ART2", "poc_script", evidence_file)
        assert aid

        artifacts = svc.list_for_case("CASE-ART2")
        assert len(artifacts) == 1
        assert artifacts[0]["size_bytes"] == len(b"print('poc')")
        assert artifacts[0]["mime_type"] in ("text/x-python", "text/plain")
        assert len(artifacts[0]["hash"]) == 64  # sha256 hex

    def test_register_from_path_raises_for_missing(self, store):
        _seed_case(store, "CASE-ART3")
        svc = ArtifactService(store)
        with pytest.raises(FileNotFoundError):
            svc.register_from_path("CASE-ART3", "poc_script", Path("/nonexistent/file.py"))

    def test_list_by_type_filter(self, store):
        _seed_case(store, "CASE-ART4")
        svc = ArtifactService(store)
        svc.register("CASE-ART4", "report", "/a/report.md", "report.md")
        svc.register("CASE-ART4", "deploy_log", "/a/deploy.log", "deploy.log")

        reports = svc.list_for_case("CASE-ART4", artifact_type="report")
        assert len(reports) == 1
        assert reports[0]["artifact_type"] == "report"

    def test_resolve_paths(self, store):
        _seed_case(store, "CASE-ART5")
        svc = ArtifactService(store)
        svc.register(
            "CASE-ART5", "deploy_log",
            "/workspaces/CASE-ART5/evidence/deploy.log", "deploy.log",
            storage_type="local_fs",
        )
        paths = svc.resolve_paths("CASE-ART5")
        assert len(paths) == 1
        assert isinstance(paths[0], Path)
        assert paths[0].name == "deploy.log"

    def test_store_and_register(self, store, tmp_path):
        _seed_case(store, "CASE-ART6")
        
        # Initialize ArtifactService WITH the backing store
        artifact_store = LocalFSArtifactStore(tmp_path / "artifacts")
        svc = ArtifactService(store, artifact_store=artifact_store)
        
        data = b"print('hello world')"
        
        aid = svc.store_and_register(
            "CASE-ART6",
            "poc_script",
            "CASE-ART6/evidence/poc.py",
            data,
        )
        
        assert aid
        
        artifacts = svc.list_for_case("CASE-ART6")
        assert len(artifacts) == 1
        
        artifact = artifacts[0]
        assert artifact["file_name"] == "poc.py"
        assert artifact["size_bytes"] == len(data)
        assert artifact["mime_type"] in ("text/x-python", "text/plain")
        
        # Verify content was actually written to the backing store
        written_data = artifact_store.get(artifact["storage_path"])
        assert written_data == data

    def test_store_and_register_raises_without_store(self, store):
        _seed_case(store, "CASE-ART7")
        
        # Initialize ArtifactService WITHOUT the backing store
        svc = ArtifactService(store)
        
        with pytest.raises(RuntimeError, match="without an ArtifactStore"):
            svc.store_and_register("CASE-ART7", "poc_script", "poc.py", b"data")


# ========================================================================== InstructionWriter (Phase 2)

class TestInstructionWriter:
    """Tests for runbook-first injection logic in instruction_writer.py."""

    from ..services.instruction_writer import build_instruction

    def _validate_run(self, task_type: str = "whitebox-analysis") -> RunModel:
        return RunModel(
            run_id="run-iw",
            case_id="CASE-IW",
            phase="validate",
            task_id=f"validate-{task_type}-abc",
            task_type=task_type,
        )

    def _deploy_run(self) -> RunModel:
        return RunModel(
            run_id="run-iw-d",
            case_id="CASE-IW",
            phase="deploy",
            task_id="deploy-project-understanding-abc",
            task_type="project-understanding",
        )

    def test_source_materials_injected_into_required_inputs(self, tmp_path):
        from ..services.instruction_writer import build_instruction
        # Create real files so os.path.exists() passes
        f1 = tmp_path / "FASTJSON2-0001.md"
        f2 = tmp_path / "poc1.java"
        f1.write_text("# report", encoding="utf-8")
        f2.write_text("// poc", encoding="utf-8")
        case = CaseModel(
            case_id="CASE-IW",
            source_materials=[str(f1), str(f2)],
        )
        run = self._validate_run()
        instr = build_instruction(case, run)

        assert str(f1) in instr["required_inputs"]
        assert str(f2) in instr["required_inputs"]
        # Neither should be annotated (files exist)
        assert not any("FILE NOT FOUND" in p for p in instr["required_inputs"])

    def test_missing_source_material_annotated(self, tmp_path):
        """Paths that don't exist on disk get [FILE NOT FOUND] annotation."""
        from ..services.instruction_writer import build_instruction
        missing = str(tmp_path / "nonexistent.md")
        case = CaseModel(case_id="CASE-IW", source_materials=[missing])
        run = self._validate_run()
        instr = build_instruction(case, run)

        annotated = [p for p in instr["required_inputs"] if "FILE NOT FOUND" in p]
        assert len(annotated) == 1
        assert missing in annotated[0]
        # runbook skill should NOT be injected — no valid source files
        assert "runbook-extraction.md" not in instr["recommended_skills"]

    def test_runbook_extraction_first_skill_when_source_materials_exist(self, tmp_path):
        from ..services.instruction_writer import build_instruction
        report = tmp_path / "report.md"
        report.write_text("# steps", encoding="utf-8")
        case = CaseModel(
            case_id="CASE-IW",
            source_materials=[str(report)],
        )
        run = self._validate_run("whitebox-analysis")
        instr = build_instruction(case, run)

        assert instr["recommended_skills"][0] == "runtime-platform/capabilities/validate/runbook-extraction.md"

    def test_runbook_note_injected_when_source_materials_exist(self, tmp_path):
        from ..services.instruction_writer import build_instruction
        report = tmp_path / "report.md"
        report.write_text("# steps", encoding="utf-8")
        case = CaseModel(
            case_id="CASE-IW",
            source_materials=[str(report)],
        )
        run = self._validate_run()
        instr = build_instruction(case, run)

        joined = " ".join(instr["notes"])
        assert "runbook-extraction.md" in joined
        assert "剧本优先" in joined

    def test_no_source_materials_does_not_add_extra_inputs(self):
        from ..services.instruction_writer import build_instruction
        case = CaseModel(case_id="CASE-IW", source_materials=[])
        run = self._validate_run()
        instr = build_instruction(case, run)

        assert instr["required_inputs"] == [
            "context/case.json", "context/run.json", "context/deployment_context.yaml"
        ]

    def test_runbook_extraction_not_added_when_no_source_materials(self):
        from ..services.instruction_writer import build_instruction
        case = CaseModel(case_id="CASE-IW", source_materials=[])
        run = self._validate_run("whitebox-analysis")
        instr = build_instruction(case, run)

        assert "runtime-platform/capabilities/validate/runbook-extraction.md" not in instr["recommended_skills"]

    def test_runbook_note_absent_when_no_source_materials(self):
        from ..services.instruction_writer import build_instruction
        case = CaseModel(case_id="CASE-IW", source_materials=[])
        run = self._validate_run()
        instr = build_instruction(case, run)

        joined = " ".join(instr["notes"])
        assert "runbook-extraction.md" not in joined

    def test_deploy_phase_ignores_source_materials_in_skills(self):
        """Deploy phase should not inject runbook-extraction even if source_materials exist."""
        from ..services.instruction_writer import build_instruction
        case = CaseModel(
            case_id="CASE-IW",
            source_materials=["E:/project/fastjson2/pocs/report.md"],
        )
        run = self._deploy_run()
        instr = build_instruction(case, run)

        assert "runtime-platform/capabilities/validate/runbook-extraction.md" not in instr["recommended_skills"]

    def test_source_materials_not_duplicated_in_required_inputs(self):
        """Same path should not appear twice in required_inputs."""
        from ..services.instruction_writer import build_instruction
        case = CaseModel(
            case_id="CASE-IW",
            source_materials=["context/case.json"],  # already in defaults
        )
        run = self._validate_run()
        instr = build_instruction(case, run)

        assert instr["required_inputs"].count("context/case.json") == 1


# ---------------------------------------------------------------------------
# R-5 Fix: Library project classification fallback in _derive_deployment_status
# ---------------------------------------------------------------------------

class TestR5LibraryProjectClassificationFallback:
    """
    Regression tests for R-5:
    When deployment_status is empty/not_started but project_classification.project_role
    is 'library' or 'toolchain', _derive_deployment_status must derive 'library-ready'
    so that is_library_mode() → is_env_ready() work correctly without needing run_status.
    """

    def test_library_role_derives_library_ready_without_run_status(self):
        from ..models.deployment_context import DeploymentContextModel
        ctx = DeploymentContextModel.from_dict({
            "environment_confirmed": True,
            "build_status": "success",
            "run_status": "not_started",  # no running process
            # deployment_status intentionally omitted (simulates Agent forgetting it)
            "project_classification": {"project_role": "library"},
        })
        assert ctx.deployment_status == "library-ready"
        assert ctx.is_library_mode() is True
        assert ctx.is_env_ready() is True

    def test_toolchain_role_derives_library_ready(self):
        from ..models.deployment_context import DeploymentContextModel
        ctx = DeploymentContextModel.from_dict({
            "environment_confirmed": True,
            "build_status": "success",
            "project_classification": {"project_role": "toolchain"},
        })
        assert ctx.deployment_status == "library-ready"

    def test_webapp_role_with_run_status_success_is_not_library_ready(self):
        """Webapp with run_status=success should be 'ready', not 'library-ready'."""
        from ..models.deployment_context import DeploymentContextModel
        ctx = DeploymentContextModel.from_dict({
            "environment_confirmed": True,
            "build_status": "success",
            "run_status": "success",       # service is actually running
            "healthcheck_status": "passed",
            "project_classification": {"project_role": "webapp"},
        })
        # Fully deployed webapp should be 'ready', not 'library-ready'
        assert ctx.deployment_status == "ready"
        assert ctx.is_library_mode() is False

    def test_explicit_deployment_status_takes_priority(self):
        """Explicitly provided deployment_status wins over derived value."""
        from ..models.deployment_context import DeploymentContextModel
        ctx = DeploymentContextModel.from_dict({
            "deployment_status": "collecting",
            "environment_confirmed": True,
            "build_status": "success",
            "project_classification": {"project_role": "library"},
        })
        # Explicit value wins
        assert ctx.deployment_status == "collecting"

    def test_library_project_env_ready_bypass_run_status(self):
        """is_env_ready() should return True for library projects without run_status=success."""
        from ..models.deployment_context import DeploymentContextModel
        ctx = DeploymentContextModel.from_dict({
            "environment_confirmed": True,
            "build_status": "success",
            "run_status": "not_started",
            "project_classification": {"project_role": "library"},
        })
        assert ctx.is_env_ready() is True
        assert ctx.is_library_mode() is True

"""
Integration tests for the repository layer.

Each test uses a fresh in-memory SQLite store so there is no cross-test
state and no filesystem pollution.
"""
from __future__ import annotations

import pytest

from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..repositories import (
    ArtifactRepository,
    CaseRepository,
    DeploymentContextRepository,
    RunRepository,
    StateTransitionRepository,
    ValidationResultRepository,
)
from ..repositories.artifact_repo import ArtifactRecord
from ..repositories.state_transition_repo import StateTransitionRecord
from ..services.sqlite_store import SQLiteRuntimeStore


@pytest.fixture()
def store(tmp_path):
    db = SQLiteRuntimeStore(tmp_path / "test.db")
    yield db
    db.close()


# ====================================================================== case

class TestCaseRepository:
    def test_upsert_and_get_by_id(self, store):
        repo = CaseRepository(store)
        case = CaseModel(
            case_id="CASE-001",
            normalized_claim="RCE via deserialization",
            boundary_type="execution",
            state="deploy",
            verdict="inconclusive",
            retry_count=1,
            notes=["analyst-note"],
            source_materials=["CVE-2024-0001"],
        )
        repo.upsert(case)

        result = repo.get_by_id("CASE-001")
        assert result is not None
        assert result.case_id == "CASE-001"
        assert result.normalized_claim == "RCE via deserialization"
        assert result.state == "deploy"
        assert result.retry_count == 1
        assert "analyst-note" in result.notes
        assert "CVE-2024-0001" in result.source_materials

    def test_upsert_updates_existing(self, store):
        repo = CaseRepository(store)
        case = CaseModel(case_id="CASE-002", state="deploy")
        repo.upsert(case)

        case.state = "validate"
        case.retry_count = 2
        repo.upsert(case)

        updated = repo.get_by_id("CASE-002")
        assert updated.state == "validate"
        assert updated.retry_count == 2

    def test_get_by_id_returns_none_for_missing(self, store):
        repo = CaseRepository(store)
        assert repo.get_by_id("NONEXISTENT") is None

    def test_list_by_state(self, store):
        repo = CaseRepository(store)
        repo.upsert(CaseModel(case_id="CASE-A", state="deploy"))
        repo.upsert(CaseModel(case_id="CASE-B", state="validate"))
        repo.upsert(CaseModel(case_id="CASE-C", state="deploy"))

        deploying = repo.list_by_state("deploy")
        assert {c.case_id for c in deploying} == {"CASE-A", "CASE-C"}

    def test_list_all(self, store):
        repo = CaseRepository(store)
        repo.upsert(CaseModel(case_id="CASE-X", state="new"))
        repo.upsert(CaseModel(case_id="CASE-Y", state="done"))
        all_cases = repo.list_all()
        ids = [c.case_id for c in all_cases]
        assert "CASE-X" in ids
        assert "CASE-Y" in ids


# ====================================================================== run

class TestRunRepository:
    def _seed_case(self, store, case_id: str = "CASE-R1") -> None:
        CaseRepository(store).upsert(CaseModel(case_id=case_id, state="deploy"))

    def test_upsert_and_get_by_run_id(self, store):
        self._seed_case(store)
        repo = RunRepository(store)
        run = RunModel(
            run_id="run-0001",
            case_id="CASE-R1",
            phase="deploy",
            task_type="local-deployment",
            status="waiting_for_agent",
        )
        repo.upsert(run)

        result = repo.get_by_run_id("run-0001")
        assert result is not None
        assert result.run_id == "run-0001"
        assert result.phase == "deploy"
        assert result.status == "waiting_for_agent"

    def test_get_latest_by_case(self, store):
        self._seed_case(store)
        repo = RunRepository(store)
        repo.upsert(RunModel(run_id="run-0001", case_id="CASE-R1", phase="deploy"))
        repo.upsert(RunModel(run_id="run-0002", case_id="CASE-R1", phase="validate"))

        latest = repo.get_latest_by_case("CASE-R1")
        assert latest is not None
        assert latest.run_id == "run-0002"

    def test_list_pending(self, store):
        self._seed_case(store, "CASE-R2")
        self._seed_case(store, "CASE-R3")
        repo = RunRepository(store)
        repo.upsert(RunModel(run_id="run-p1", case_id="CASE-R2", status="waiting_for_agent"))
        repo.upsert(RunModel(run_id="run-p2", case_id="CASE-R3", status="consumed"))
        repo.upsert(RunModel(run_id="run-p3", case_id="CASE-R2", status="waiting_for_agent"))

        pending = repo.list_pending()
        run_ids = {r.run_id for r in pending}
        assert "run-p1" in run_ids
        assert "run-p3" in run_ids
        assert "run-p2" not in run_ids


# ================================================================ deployment context

class TestDeploymentContextRepository:
    def _seed(self, store, case_id: str = "CASE-DC1", run_id: str = "run-dc1") -> None:
        CaseRepository(store).upsert(CaseModel(case_id=case_id, state="deploy"))
        RunRepository(store).upsert(RunModel(run_id=run_id, case_id=case_id))

    def test_upsert_and_get_by_run(self, store):
        self._seed(store)
        repo = DeploymentContextRepository(store)
        ctx = DeploymentContextModel(
            project_root="/srv/app",
            target_project_name="demo",
            deployment_status="ready",
            base_url="http://127.0.0.1:8080",
            listen_port=8080,
            environment_confirmed=True,
            build_status="success",
            run_status="success",
            healthcheck_status="success",
            raw_evidence_locations=["evidence/deploy.log"],
            runtime_stack={"language": "java", "framework": "spring"},
            dependencies={"db": [{"type": "postgres"}]},
            auth={"has_auth": True, "mechanism": "bearer"},
        )
        repo.upsert(ctx, case_id="CASE-DC1", run_id="run-dc1")

        result = repo.get_by_run("CASE-DC1", "run-dc1")
        assert result is not None
        assert result.project_root == "/srv/app"
        assert result.deployment_status == "ready"
        assert result.base_url == "http://127.0.0.1:8080"
        assert result.listen_port == 8080
        assert result.environment_confirmed is True
        assert result.runtime_stack["language"] == "java"
        assert result.auth["mechanism"] == "bearer"
        assert "evidence/deploy.log" in result.raw_evidence_locations

    def test_get_latest_by_case(self, store):
        self._seed(store, "CASE-DC2", "run-dc2a")
        RunRepository(store).upsert(RunModel(run_id="run-dc2b", case_id="CASE-DC2"))
        repo = DeploymentContextRepository(store)
        repo.upsert(
            DeploymentContextModel(deployment_status="collecting"),
            case_id="CASE-DC2", run_id="run-dc2a",
        )
        repo.upsert(
            DeploymentContextModel(deployment_status="ready"),
            case_id="CASE-DC2", run_id="run-dc2b",
        )
        latest = repo.get_latest_by_case("CASE-DC2")
        assert latest is not None
        assert latest.deployment_status == "ready"

    def test_returns_none_for_missing(self, store):
        repo = DeploymentContextRepository(store)
        assert repo.get_by_run("GHOST", "run-0") is None


# ================================================================ validation result

class TestValidationResultRepository:
    def _seed(self, store, case_id: str = "CASE-VR1", run_id: str = "run-vr1") -> None:
        CaseRepository(store).upsert(CaseModel(case_id=case_id, state="validate"))
        RunRepository(store).upsert(RunModel(run_id=run_id, case_id=case_id))

    def test_upsert_and_get_by_run(self, store):
        self._seed(store)
        repo = ValidationResultRepository(store)
        result = ResultModel(
            task_id="validate-blackbox-001",
            status="succeeded",
            summary="RCE confirmed via JNDI",
            findings=[{"type": "rce", "severity": "critical"}],
            evidence=[{"type": "log", "path": "evidence/vuln.log"}],
            suggested_next_action="terminate_case",
            verdict="confirmed",
            confidence=0.97,
            output_files=["evidence/poc.py"],
        )
        repo.upsert(result, case_id="CASE-VR1", run_id="run-vr1")

        fetched = repo.get_by_run("CASE-VR1", "run-vr1")
        assert fetched is not None
        assert fetched.task_id == "validate-blackbox-001"
        assert fetched.status == "succeeded"
        assert fetched.verdict == "confirmed"
        assert fetched.confidence == pytest.approx(0.97)
        assert fetched.findings[0]["severity"] == "critical"
        assert "evidence/poc.py" in fetched.output_files

    def test_upsert_overwrites_on_conflict(self, store):
        self._seed(store)
        repo = ValidationResultRepository(store)
        repo.upsert(
            ResultModel(task_id="t1", status="failed", summary="first attempt",
                        suggested_next_action="retry"),
            case_id="CASE-VR1", run_id="run-vr1",
        )
        repo.upsert(
            ResultModel(task_id="t1", status="succeeded", summary="second attempt",
                        suggested_next_action="terminate_case"),
            case_id="CASE-VR1", run_id="run-vr1",
        )
        fetched = repo.get_by_run("CASE-VR1", "run-vr1")
        assert fetched.status == "succeeded"
        assert fetched.suggested_next_action == "terminate_case"

    def test_list_by_case(self, store):
        self._seed(store, "CASE-VR2", "run-vr2a")
        RunRepository(store).upsert(RunModel(run_id="run-vr2b", case_id="CASE-VR2"))
        repo = ValidationResultRepository(store)
        repo.upsert(ResultModel(task_id="t-a", status="failed", summary="a",
                                suggested_next_action="retry"),
                    case_id="CASE-VR2", run_id="run-vr2a")
        repo.upsert(ResultModel(task_id="t-b", status="succeeded", summary="b",
                                suggested_next_action="terminate_case"),
                    case_id="CASE-VR2", run_id="run-vr2b")
        results = repo.list_by_case("CASE-VR2")
        assert len(results) == 2
        task_ids = {r.task_id for r in results}
        assert task_ids == {"t-a", "t-b"}


# ====================================================================== artifact

class TestArtifactRepository:
    def test_insert_and_list_by_case(self, store):
        CaseRepository(store).upsert(CaseModel(case_id="CASE-ART1", state="validate"))
        repo = ArtifactRepository(store)

        aid = repo.insert_index(ArtifactRecord(
            case_id="CASE-ART1",
            artifact_type="deploy_log",
            storage_type="local_fs",
            storage_path="/workspaces/CASE-ART1/evidence/deploy.log",
            file_name="deploy.log",
            mime_type="text/plain",
            size_bytes=4096,
            description="Deploy stdout capture",
        ))
        assert aid  # non-empty uuid

        records = repo.list_by_case("CASE-ART1")
        assert len(records) == 1
        assert records[0].file_name == "deploy.log"
        assert records[0].artifact_type == "deploy_log"
        assert records[0].size_bytes == 4096

    def test_list_by_run(self, store):
        CaseRepository(store).upsert(CaseModel(case_id="CASE-ART2", state="validate"))
        RunRepository(store).upsert(RunModel(run_id="run-art2", case_id="CASE-ART2"))
        repo = ArtifactRepository(store)
        repo.insert_index(ArtifactRecord(
            case_id="CASE-ART2", run_id="run-art2",
            artifact_type="poc_script",
            storage_type="local_fs",
            storage_path="/workspaces/CASE-ART2/evidence/poc.py",
            file_name="poc.py",
        ))
        run_records = repo.list_by_run("run-art2")
        assert len(run_records) == 1
        assert run_records[0].file_name == "poc.py"

    def test_list_by_type(self, store):
        CaseRepository(store).upsert(CaseModel(case_id="CASE-ART3", state="validate"))
        repo = ArtifactRepository(store)
        repo.insert_index(ArtifactRecord(
            case_id="CASE-ART3", artifact_type="report",
            storage_type="local_fs", storage_path="/a/report.md", file_name="report.md",
        ))
        repo.insert_index(ArtifactRecord(
            case_id="CASE-ART3", artifact_type="deploy_log",
            storage_type="local_fs", storage_path="/a/deploy.log", file_name="deploy.log",
        ))
        reports = repo.list_by_type("CASE-ART3", "report")
        assert len(reports) == 1
        assert reports[0].artifact_type == "report"


# ================================================================ state transition

class TestStateTransitionRepository:
    def test_record_and_list(self, store):
        CaseRepository(store).upsert(CaseModel(case_id="CASE-ST1", state="deploy"))
        repo = StateTransitionRepository(store)

        repo.record(StateTransitionRecord(
            case_id="CASE-ST1",
            from_state="new",
            to_state="deploy",
            reason="initial start",
        ))
        repo.record(StateTransitionRecord(
            case_id="CASE-ST1",
            from_state="deploy",
            to_state="validate",
            reason="deploy succeeded",
            trigger_source="orchestrator",
        ))

        history = repo.list_by_case("CASE-ST1")
        assert len(history) == 2
        assert history[0].from_state == "new"
        assert history[0].to_state == "deploy"
        assert history[1].to_state == "validate"

    def test_get_latest(self, store):
        CaseRepository(store).upsert(CaseModel(case_id="CASE-ST2", state="confirmed"))
        repo = StateTransitionRepository(store)
        repo.record(StateTransitionRecord(case_id="CASE-ST2", from_state="new", to_state="deploy"))
        repo.record(StateTransitionRecord(case_id="CASE-ST2", from_state="deploy", to_state="validate"))
        repo.record(StateTransitionRecord(case_id="CASE-ST2", from_state="validate", to_state="confirmed"))

        latest = repo.get_latest("CASE-ST2")
        assert latest is not None
        assert latest.to_state == "confirmed"

    def test_each_record_has_unique_id(self, store):
        CaseRepository(store).upsert(CaseModel(case_id="CASE-ST3", state="deploy"))
        repo = StateTransitionRepository(store)
        # rapid successive writes — old id scheme would have collided
        for _ in range(5):
            repo.record(StateTransitionRecord(
                case_id="CASE-ST3", from_state="a", to_state="b"
            ))
        history = repo.list_by_case("CASE-ST3")
        assert len(history) == 5  # no IntegrityError, all rows distinct

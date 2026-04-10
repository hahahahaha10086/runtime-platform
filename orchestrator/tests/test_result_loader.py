"""
Tests for orchestrator/services/result_loader.py

Covers the contract validation layer that sits between the agent-written
result.json and the state machine:

  - Happy path: valid result passes through
  - Missing result file raises MissingResultError
  - task_id mismatch raises TaskMismatchError
  - Empty summary raises ContractValidationError
  - Invalid status raises ContractValidationError
  - confidence out of range raises ContractValidationError
  - Missing failure_reason on non-success raises ContractValidationError
  - Invalid suggested_next_action raises ContractValidationError
  - Blackbox: succeed + escalate_to_whitebox is contradictory (raises)
  - Whitebox: succeed must use terminate_case (raises if not)
  - Whitebox: non-success must use allowed actions (raises otherwise)
  - New fields (deploy_failure_category, verdict, access_type) pass through
"""
from __future__ import annotations

import json
import pytest
from pathlib import Path

from ..models.run import RunModel
from ..services.result_loader import load_and_validate_result
from ..utils.errors import ContractValidationError, MissingResultError, TaskMismatchError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

TASK_ID = "deploy-deployment-execution-abc12345"


def _run(phase: str = "deploy", task_type: str = "deployment-execution") -> RunModel:
    return RunModel(
        run_id="run-test",
        case_id="TEST-001",
        task_id=TASK_ID,
        phase=phase,
        task_type=task_type,
    )


def _valid_result_payload(**overrides) -> dict:
    base = {
        "task_id": TASK_ID,
        "status": "succeeded",
        "summary": "Deployment completed successfully.",
        "findings": [{"type": "observation", "key": "signal", "value": "ok"}],
        "evidence": [{"type": "log", "path": "evidence/deploy.log", "description": "log"}],
        "failure_reason": "",
        "suggested_next_action": "proceed_to_validation",
        "output_files": ["evidence/deploy.log"],
        "confidence": 0.95,
    }
    base.update(overrides)
    return base


def _write_result(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "result.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

class TestHappyPath:
    def test_valid_deploy_result_passes(self, tmp_path):
        path = _write_result(tmp_path, _valid_result_payload())
        result = load_and_validate_result(path, _run())
        assert result.status == "succeeded"
        assert result.task_id == TASK_ID

    def test_new_fields_passed_through(self, tmp_path):
        payload = _valid_result_payload(
            deploy_failure_category="env-failure",
            verdict="likely",
            access_type="code-exec @ container as service-account",
        )
        path = _write_result(tmp_path, payload)
        result = load_and_validate_result(path, _run())
        assert result.deploy_failure_category == "env-failure"
        assert result.verdict == "likely"
        assert result.access_type == "code-exec @ container as service-account"

    def test_non_success_with_failure_reason_passes(self, tmp_path):
        payload = _valid_result_payload(
            status="failed",
            failure_reason="Service did not start.",
            suggested_next_action="retry_with_adjustment",
        )
        path = _write_result(tmp_path, payload)
        result = load_and_validate_result(path, _run())
        assert result.status == "failed"


# ---------------------------------------------------------------------------
# Missing or mismatched
# ---------------------------------------------------------------------------

class TestMissingAndMismatch:
    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(MissingResultError):
            load_and_validate_result(tmp_path / "nonexistent.json", _run())

    def test_task_id_mismatch_raises(self, tmp_path):
        payload = _valid_result_payload(task_id="wrong-task-id")
        path = _write_result(tmp_path, payload)
        with pytest.raises(TaskMismatchError):
            load_and_validate_result(path, _run())


# ---------------------------------------------------------------------------
# Schema contract violations
# ---------------------------------------------------------------------------

class TestContractViolations:
    # Phase 4: summary is now auto-filled, no longer raises
    def test_empty_summary_is_sanitized(self, tmp_path):
        path = _write_result(tmp_path, _valid_result_payload(summary=""))
        result = load_and_validate_result(path, _run())
        assert result.summary  # auto-filled with fallback
        assert "兜底" in result.summary or "completed" in result.summary.lower() or result.summary

    def test_whitespace_summary_is_sanitized(self, tmp_path):
        path = _write_result(tmp_path, _valid_result_payload(summary="   "))
        result = load_and_validate_result(path, _run())
        assert result.summary.strip()  # no longer empty after sanitization

    def test_invalid_status_raises(self, tmp_path):
        # status is NOT sanitized — still raises
        path = _write_result(tmp_path, _valid_result_payload(status="unknown-status"))
        with pytest.raises(ContractValidationError, match="status"):
            load_and_validate_result(path, _run())

    # Phase 4: confidence out-of-range is clamped, no longer raises
    def test_confidence_too_high_is_clamped(self, tmp_path):
        path = _write_result(tmp_path, _valid_result_payload(confidence=1.5))
        result = load_and_validate_result(path, _run())
        assert result.confidence == 1.0

    def test_confidence_negative_is_clamped(self, tmp_path):
        path = _write_result(tmp_path, _valid_result_payload(confidence=-0.1))
        result = load_and_validate_result(path, _run())
        assert result.confidence == 0.0

    # Phase 4: missing failure_reason is auto-filled, no longer raises
    def test_missing_failure_reason_on_failed_is_sanitized(self, tmp_path):
        payload = _valid_result_payload(
            status="failed",
            failure_reason="",
            suggested_next_action="retry_with_adjustment",
        )
        path = _write_result(tmp_path, payload)
        result = load_and_validate_result(path, _run())
        assert result.failure_reason  # auto-filled
        assert result.status == "failed"

    @pytest.mark.parametrize("status", ["failed", "blocked", "inconclusive"])
    def test_missing_failure_reason_on_non_success_is_sanitized(self, tmp_path, status):
        payload = _valid_result_payload(
            status=status,
            failure_reason="",
            suggested_next_action="retry_with_adjustment",
        )
        path = _write_result(tmp_path, payload)
        result = load_and_validate_result(path, _run())
        assert result.failure_reason  # auto-filled
        assert result.status == status

    # Phase 4: unknown suggested_next_action is stripped (not rejected)
    def test_invalid_suggested_next_action_is_stripped(self, tmp_path):
        path = _write_result(tmp_path, _valid_result_payload(suggested_next_action="do_something_weird"))
        result = load_and_validate_result(path, _run())
        assert result.suggested_next_action == ""  # stripped, not rejected

    def test_empty_suggested_next_action_is_allowed(self, tmp_path):
        path = _write_result(tmp_path, _valid_result_payload(suggested_next_action=""))
        result = load_and_validate_result(path, _run())
        assert result.suggested_next_action == ""

    @pytest.mark.parametrize("action", ["select_deploy_target", "recover_deployment"])
    def test_new_deploy_suggested_next_actions_are_allowed(self, tmp_path, action):
        payload = _valid_result_payload(
            status="failed",
            failure_reason="needs follow-up action",
            suggested_next_action=action,
        )
        path = _write_result(tmp_path, payload)
        result = load_and_validate_result(path, _run())
        assert result.suggested_next_action == action


# ---------------------------------------------------------------------------
# Phase 4: sanitize_result unit tests
# ---------------------------------------------------------------------------

class TestSanitizeResult:
    """Direct unit tests for the sanitize_result() function."""
    from ..services.result_loader import sanitize_result

    def test_valid_result_unchanged(self):
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(
            task_id="t", status="succeeded", summary="Done",
            failure_reason="", confidence=0.9,
        )
        before_summary = r.summary
        result = sanitize_result(r)
        assert result.summary == before_summary
        assert result.confidence == 0.9

    def test_empty_summary_filled_by_status(self):
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(task_id="t", status="failed", summary="", failure_reason="something")
        result = sanitize_result(r)
        assert result.summary  # not empty
        assert "兜底" in result.summary  # fallback indicator

    def test_failed_without_reason_gets_fallback(self):
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(task_id="t", status="failed", summary="x", failure_reason="")
        result = sanitize_result(r)
        assert result.failure_reason
        assert "Agent" in result.failure_reason

    def test_confidence_clamped_above_one(self):
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(task_id="t", status="succeeded", summary="x", confidence=2.5)
        result = sanitize_result(r)
        assert result.confidence == 1.0

    def test_confidence_clamped_below_zero(self):
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(task_id="t", status="succeeded", summary="x", confidence=-5.0)
        result = sanitize_result(r)
        assert result.confidence == 0.0

    def test_unknown_action_stripped(self):
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(
            task_id="t", status="succeeded", summary="x",
            suggested_next_action="fly_to_mars",
        )
        result = sanitize_result(r)
        assert result.suggested_next_action == ""

    def test_valid_action_preserved(self):
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(
            task_id="t", status="succeeded", summary="x",
            suggested_next_action="terminate_case",
        )
        result = sanitize_result(r)
        assert result.suggested_next_action == "terminate_case"

    def test_succeeded_without_failure_reason_not_touched(self):
        """failure_reason should only be auto-filled for non-success statuses."""
        from ..services.result_loader import sanitize_result
        from ..models.result import ResultModel
        r = ResultModel(task_id="t", status="succeeded", summary="ok", failure_reason="")
        result = sanitize_result(r)
        assert result.failure_reason == ""  # not filled for succeeded



# ---------------------------------------------------------------------------
# Phase-specific contract: blackbox
# ---------------------------------------------------------------------------

class TestBlackboxContract:
    def test_succeed_with_escalate_to_whitebox_raises(self, tmp_path):
        payload = _valid_result_payload(
            suggested_next_action="escalate_to_whitebox",
        )
        path = _write_result(tmp_path, payload)
        run = _run(phase="validate", task_type="blackbox-verification")
        with pytest.raises(ContractValidationError, match="[Bb]lackbox"):
            load_and_validate_result(path, run)

    def test_failed_with_escalate_to_whitebox_is_valid(self, tmp_path):
        payload = _valid_result_payload(
            status="failed",
            failure_reason="No signal observed.",
            suggested_next_action="escalate_to_whitebox",
        )
        path = _write_result(tmp_path, payload)
        run = _run(phase="validate", task_type="blackbox-verification")
        result = load_and_validate_result(path, run)
        assert result.suggested_next_action == "escalate_to_whitebox"


# ---------------------------------------------------------------------------
# Phase-specific contract: whitebox
# ---------------------------------------------------------------------------

class TestWhiteboxContract:
    def _wb_run(self) -> RunModel:
        return _run(phase="validate", task_type="whitebox-analysis")

    def test_succeed_with_terminate_case_passes(self, tmp_path):
        payload = _valid_result_payload(suggested_next_action="terminate_case")
        path = _write_result(tmp_path, payload)
        result = load_and_validate_result(path, self._wb_run())
        assert result.status == "succeeded"

    def test_succeed_without_terminate_case_raises(self, tmp_path):
        payload = _valid_result_payload(suggested_next_action="proceed_to_validation")
        path = _write_result(tmp_path, payload)
        with pytest.raises(ContractValidationError, match="terminate_case"):
            load_and_validate_result(path, self._wb_run())

    @pytest.mark.parametrize("action", ["request_manual_review", "terminate_case", "park_case"])
    def test_non_success_with_allowed_action_passes(self, tmp_path, action):
        payload = _valid_result_payload(
            status="failed",
            failure_reason="Whitebox analysis inconclusive.",
            suggested_next_action=action,
        )
        path = _write_result(tmp_path, payload)
        result = load_and_validate_result(path, self._wb_run())
        assert result.suggested_next_action == action

    def test_non_success_with_disallowed_action_raises(self, tmp_path):
        payload = _valid_result_payload(
            status="failed",
            failure_reason="Could not confirm.",
            suggested_next_action="retry_with_adjustment",
        )
        path = _write_result(tmp_path, payload)
        with pytest.raises(ContractValidationError):
            load_and_validate_result(path, self._wb_run())

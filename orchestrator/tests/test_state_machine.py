"""
Tests for orchestrator/services/state_machine.py

Covers the full case lifecycle through consume_result and decide_next_step:

  Deploy paths:
    - deploy succeed -> env-ready
    - deploy unrecoverable -> rejected (terminal)
    - deploy precondition-not-met -> parked (terminal)
    - deploy env-failure within budget -> completed + retry_count incremented
    - deploy env-failure budget exhausted -> parked (terminal)
    - deploy strategy-failure -> switch strategy note appended

  Validate paths:
    - blackbox succeed + terminate_case -> confirmed (terminal)
    - blackbox succeed + no terminate -> completed (keep testing)
    - blackbox failed, below limit -> completed + escalation not triggered
    - blackbox failed, at limit -> escalation_level=whitebox
    - whitebox succeed + terminate_case -> confirmed (terminal)
    - whitebox failed + rejected verdict + terminate_case -> rejected (terminal)
    - whitebox inconclusive -> parked (terminal)
    - whitebox explicit manual-review -> manual-review (terminal)

  decide_next_step:
    - terminal state returns terminate
    - waiting_for_agent returns await_result
    - new case with no deployment context -> issue deploy instruction
    - env-ready case -> issue validate instruction
"""
from __future__ import annotations

import pytest

from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..services.state_machine import (
    consume_result,
    decide_next_step,
    new_deploy_run,
    new_validate_run,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _case(state: str = "new", escalation: str = "none", retry: int = 0) -> CaseModel:
    return CaseModel(case_id="TEST-001", state=state, retry_count=retry, escalation_level=escalation)


def _deploy_run(retry_count: int = 0) -> RunModel:
    return RunModel(
        run_id="run-d",
        case_id="TEST-001",
        phase="deploy",
        task_type="deployment-execution",
        retry_count=retry_count,
    )


def _blackbox_run(retry_count: int = 0) -> RunModel:
    return RunModel(
        run_id="run-bb",
        case_id="TEST-001",
        phase="validate",
        task_type="blackbox-verification",
        retry_count=retry_count,
    )


def _whitebox_run(retry_count: int = 0) -> RunModel:
    return RunModel(
        run_id="run-wb",
        case_id="TEST-001",
        phase="validate",
        task_type="whitebox-analysis",
        retry_count=retry_count,
    )


def _result(**kwargs) -> ResultModel:
    defaults = {"task_id": "task-test", "status": "failed", "failure_reason": "test"}
    defaults.update(kwargs)
    return ResultModel(**defaults)


# ---------------------------------------------------------------------------
# Deploy result consumption
# ---------------------------------------------------------------------------

class TestDeployResultConsumption:
    def test_succeed_proceed_to_validation(self):
        case = _case()
        run = _deploy_run()
        result = _result(status="succeeded", failure_reason="", suggested_next_action="proceed_to_validation")
        step = consume_result(case, run, result)
        assert case.state == "env-ready"
        assert step.action == "completed"

    def test_succeed_without_proceed_stays_triaged(self):
        case = _case()
        run = _deploy_run()
        result = _result(status="succeeded", failure_reason="", suggested_next_action="retry_same_phase")
        consume_result(case, run, result)
        assert case.state == "triaged"

    def test_unrecoverable_becomes_rejected(self):
        case = _case()
        run = _deploy_run()
        result = _result(deploy_failure_category="unrecoverable")
        step = consume_result(case, run, result)
        assert case.state == "rejected"
        assert case.verdict == "rejected"
        assert step.action == "terminate"

    def test_precondition_not_met_becomes_parked(self):
        case = _case()
        run = _deploy_run()
        result = _result(deploy_failure_category="precondition-not-met")
        step = consume_result(case, run, result)
        assert case.state == "parked"
        assert step.action == "terminate"

    def test_env_failure_within_budget_increments_retry(self):
        case = _case()
        run = _deploy_run(retry_count=0)
        result = _result(deploy_failure_category="env-failure")
        step = consume_result(case, run, result)
        assert step.action == "completed"
        assert case.state not in {"rejected", "parked"}
        assert run.retry_count == 1

    def test_env_failure_budget_exhausted_parks(self):
        case = _case(retry=2)
        run = _deploy_run(retry_count=2)
        result = _result(deploy_failure_category="env-failure")
        step = consume_result(case, run, result)
        assert case.state == "parked"
        assert step.action == "terminate"

    def test_strategy_failure_appends_note(self):
        case = _case()
        run = _deploy_run()
        result = _result(deploy_failure_category="strategy-failure")
        consume_result(case, run, result)
        assert any("strategy" in note for note in case.notes)

    def test_failure_category_persisted_on_case(self):
        case = _case()
        run = _deploy_run()
        result = _result(deploy_failure_category="env-failure")
        consume_result(case, run, result)
        assert case.deploy_failure_category == "env-failure"

    def test_target_mismatch_stays_triaged(self):
        case = _case()
        run = _deploy_run()
        result = _result(deploy_failure_category="target-mismatch")
        step = consume_result(case, run, result)
        assert case.state == "triaged"
        assert step.action == "completed"
        assert case.state != "parked"
        assert any("retarget" in note for note in case.notes)

    def test_recoverable_stopped_deployment_stays_triaged(self):
        case = _case()
        run = _deploy_run()
        result = _result(deploy_failure_category="recoverable-stopped-deployment")
        step = consume_result(case, run, result)
        assert case.state == "triaged"
        assert step.action == "completed"
        assert case.state != "parked"
        assert any("recover" in note for note in case.notes)


# ---------------------------------------------------------------------------
# Validate result consumption: blackbox
# ---------------------------------------------------------------------------

class TestBlackboxResultConsumption:
    def test_succeed_terminate_case_confirms(self):
        case = _case(state="testing")
        run = _blackbox_run()
        result = _result(status="succeeded", failure_reason="", suggested_next_action="terminate_case", verdict="confirmed")
        step = consume_result(case, run, result)
        assert case.state == "confirmed"
        assert case.verdict == "confirmed"
        assert step.action == "terminate"

    def test_succeed_no_terminate_keeps_testing(self):
        case = _case(state="testing")
        run = _blackbox_run()
        result = _result(status="succeeded", failure_reason="", suggested_next_action="retry_with_adjustment")
        step = consume_result(case, run, result)
        assert case.state == "testing"
        assert step.action == "completed"

    def test_failed_below_limit_does_not_escalate(self):
        case = _case(state="testing")
        run = _blackbox_run(retry_count=0)
        result = _result()
        consume_result(case, run, result)
        assert case.escalation_level == "none"

    def test_failed_at_limit_escalates_to_whitebox(self):
        case = _case(state="testing")
        run = _blackbox_run(retry_count=2)  # hit limit
        result = _result()
        consume_result(case, run, result)
        assert case.escalation_level == "whitebox"

    def test_access_type_persisted(self):
        case = _case(state="testing")
        run = _blackbox_run()
        result = _result(status="succeeded", failure_reason="", access_type="code-exec @ container as service-account")
        consume_result(case, run, result)
        assert case.access_type == "code-exec @ container as service-account"

    def test_verdict_updated_from_result(self):
        case = _case(state="testing")
        run = _blackbox_run()
        result = _result(status="succeeded", failure_reason="", verdict="likely")
        consume_result(case, run, result)
        assert case.verdict == "likely"


# ---------------------------------------------------------------------------
# Validate result consumption: whitebox
# ---------------------------------------------------------------------------

class TestWhiteboxResultConsumption:
    def test_succeed_terminate_confirms(self):
        case = _case(state="testing", escalation="whitebox")
        run = _whitebox_run()
        result = _result(status="succeeded", failure_reason="", suggested_next_action="terminate_case", verdict="confirmed")
        step = consume_result(case, run, result)
        assert case.state == "confirmed"
        assert step.action == "terminate"

    def test_rejected_verdict_terminate_rejects(self):
        case = _case(state="testing", escalation="whitebox")
        run = _whitebox_run()
        result = _result(verdict="rejected", suggested_next_action="terminate_case")
        step = consume_result(case, run, result)
        assert case.state == "rejected"
        assert step.action == "terminate"

    def test_inconclusive_verdict_parks(self):
        case = _case(state="testing", escalation="whitebox")
        run = _whitebox_run()
        result = _result(verdict="inconclusive", suggested_next_action="retry_with_adjustment")
        step = consume_result(case, run, result)
        assert case.state == "parked"
        assert step.action == "terminate"

    def test_explicit_manual_review(self):
        case = _case(state="testing", escalation="whitebox")
        run = _whitebox_run()
        result = _result(suggested_next_action="request_manual_review")
        step = consume_result(case, run, result)
        assert case.state == "manual-review"
        assert step.action == "terminate"

    def test_retry_exhaustion_triggers_manual_review(self):
        case = _case(state="testing", escalation="whitebox")
        run = _whitebox_run(retry_count=1)  # WHITEBOX_RETRY_LIMIT=2
        result = _result(suggested_next_action="retry_with_adjustment")
        step = consume_result(case, run, result)
        assert case.state == "manual-review"
        assert step.action == "terminate"


# ---------------------------------------------------------------------------
# decide_next_step
# ---------------------------------------------------------------------------

class TestDecideNextStep:
    def test_terminal_state_terminates(self):
        for state in ("confirmed", "rejected", "manual-review", "parked"):
            case = _case(state=state)
            run = _deploy_run()
            step = decide_next_step(case, run, None)
            assert step.action == "terminate", f"expected terminate for state={state}"

    def test_waiting_for_agent_returns_await(self):
        case = _case(state="triaged")
        run = _deploy_run()
        run.status = "waiting_for_agent"
        step = decide_next_step(case, run, None)
        assert step.action == "await_result"

    def test_new_case_no_env_issues_deploy(self):
        case = _case(state="new")
        run = _deploy_run()
        step = decide_next_step(case, run, None)
        assert step.action == "issue_instruction"
        assert step.run is not None
        assert step.run.phase == "deploy"

    def test_env_ready_issues_validate(self):
        case = _case(state="env-ready")
        run = _deploy_run()
        step = decide_next_step(case, run, None)
        assert step.action == "issue_instruction"
        assert step.run is not None
        assert step.run.phase == "validate"

    def test_testing_state_issues_validate(self):
        case = _case(state="testing")
        run = _blackbox_run()
        step = decide_next_step(case, run, None)
        assert step.action == "issue_instruction"
        assert step.run is not None
        assert step.run.phase == "validate"

    def test_whitebox_escalation_issues_whitebox_run(self):
        case = _case(state="testing", escalation="whitebox")
        run = _blackbox_run()
        step = decide_next_step(case, run, None)
        assert step.run is not None
        assert step.run.task_type == "whitebox-analysis"


# ---------------------------------------------------------------------------
# new_deploy_run / new_validate_run
# ---------------------------------------------------------------------------

class TestRunConstructors:
    def test_new_deploy_run_carries_retry_count(self):
        case = _case()
        previous = _deploy_run(retry_count=2)
        run = new_deploy_run(case, previous)
        assert run.retry_count == 2
        assert run.phase == "deploy"

    def test_new_validate_run_blackbox_by_default(self):
        case = _case(escalation="none")
        previous = _deploy_run()
        run = new_validate_run(case, previous)
        assert run.task_type == "blackbox-verification"
        assert run.escalation_level == "blackbox"

    def test_new_validate_run_whitebox_when_escalated(self):
        case = _case(escalation="whitebox")
        previous = _blackbox_run()
        run = new_validate_run(case, previous)
        assert run.task_type == "whitebox-analysis"
        assert run.escalation_level == "whitebox"


# ---------------------------------------------------------------------------
# Library / Whitebox bypass (Phase 1)
# ---------------------------------------------------------------------------

def _library_deployment_context(**overrides) -> DeploymentContextModel:
    """A deployment context that represents a compiled-but-not-running library."""
    data = dict(
        project_root="/project/fastjson2",
        environment_confirmed=True,
        build_status="success",
        run_status="not_applicable",
        healthcheck_status="not_applicable",
        deployment_status="library-ready",
        project_classification={"project_role": "library"},
    )
    data.update(overrides)
    return DeploymentContextModel.from_dict(data)


class TestLibraryBypass:
    def test_library_context_is_env_ready_without_run_status(self):
        ctx = _library_deployment_context()
        assert ctx.is_env_ready() is True

    def test_library_context_requires_build_success(self):
        ctx = _library_deployment_context(build_status="failed")
        assert ctx.is_env_ready() is False

    def test_library_context_respects_manual_review(self):
        ctx = _library_deployment_context(requires_manual_review=True)
        assert ctx.is_env_ready() is False

    def test_library_context_requires_env_confirmed(self):
        ctx = _library_deployment_context(environment_confirmed=False)
        assert ctx.is_env_ready() is False

    def test_library_context_preferred_mode_is_whitebox(self):
        ctx = _library_deployment_context()
        assert ctx.verification_ready.get("preferred_validation_mode") == "whitebox"

    def test_library_context_reachable_is_false(self):
        ctx = _library_deployment_context()
        assert ctx.verification_ready.get("reachable") is False

    def test_decide_next_step_library_auto_escalates_to_whitebox(self):
        """Library context env-ready should auto-set case.escalation_level=whitebox."""
        case = _case(state="triaged")
        run = _deploy_run()
        ctx = _library_deployment_context()

        step = decide_next_step(case, run, ctx)

        assert step.action == "issue_instruction"
        assert step.run is not None
        assert step.run.phase == "validate"
        assert step.run.task_type == "whitebox-analysis"
        assert case.escalation_level == "whitebox"

    def test_decide_next_step_normal_project_no_whitebox_auto(self):
        """Non-library context should NOT auto-escalate to whitebox."""
        case = _case(state="triaged")
        run = _deploy_run()
        ctx = DeploymentContextModel.from_dict(dict(
            environment_confirmed=True,
            build_status="success",
            run_status="success",
            healthcheck_status="passed",
            deployment_status="ready",
        ))

        step = decide_next_step(case, run, ctx)

        assert step.action == "issue_instruction"
        assert step.run is not None
        assert step.run.task_type == "blackbox-verification"
        assert case.escalation_level == "none"


class TestDeploymentContextLibraryMode:
    def test_is_library_mode_by_deployment_status(self):
        ctx = DeploymentContextModel.from_dict({"deployment_status": "library-ready"})
        assert ctx.is_library_mode() is True

    def test_is_library_mode_whitebox_ready(self):
        ctx = DeploymentContextModel.from_dict({"deployment_status": "whitebox-ready"})
        assert ctx.is_library_mode() is True

    def test_is_library_mode_by_project_role(self):
        ctx = DeploymentContextModel.from_dict({
            "project_classification": {"project_role": "library"},
        })
        assert ctx.is_library_mode() is True

    def test_is_library_mode_toolchain(self):
        ctx = DeploymentContextModel.from_dict({
            "project_classification": {"project_role": "toolchain"},
        })
        assert ctx.is_library_mode() is True

    def test_is_library_mode_false_for_application(self):
        ctx = DeploymentContextModel.from_dict({
            "deployment_status": "ready",
            "project_classification": {"project_role": "application"},
        })
        assert ctx.is_library_mode() is False

    def test_derive_status_not_applicable_run_status_gives_library_ready(self):
        """run_status=not_applicable + build=success + env_confirmed should produce library-ready."""
        ctx = DeploymentContextModel.from_dict(dict(
            environment_confirmed=True,
            build_status="success",
            run_status="not_applicable",
        ))
        assert ctx.deployment_status == "library-ready"

    def test_derive_status_empty_run_status_gives_library_ready(self):
        ctx = DeploymentContextModel.from_dict(dict(
            environment_confirmed=True,
            build_status="success",
            run_status="",
        ))
        assert ctx.deployment_status == "library-ready"


# ============================================================================
# Phase 3: Defense-Bypass Confirmation
# ============================================================================

class TestPhase3BypassConfirmation:
    """Tests for class-load bypass detection and confirmed-via-bypass state machine path."""

    from ..services.escalation import (
        has_class_load_bypass,
        should_confirm_bypass,
        verdict_from_result,
        CLASS_LOAD_BYPASS_SIGNALS,
    )

    def _wb_run(self) -> RunModel:
        return RunModel(
            run_id="run-bypass",
            case_id="TEST-001",
            phase="validate",
            task_type="whitebox-analysis",
            task_id="validate-whitebox-abc",
        )

    def _bb_run(self) -> RunModel:
        return RunModel(
            run_id="run-bypass-bb",
            case_id="TEST-001",
            phase="validate",
            task_type="blackbox-verification",
            task_id="validate-blackbox-abc",
        )

    # -------------------------------------------------------------------
    # has_class_load_bypass: bypass_signals field
    # -------------------------------------------------------------------

    def test_bypass_detected_via_bypass_signals_field(self):
        from ..services.escalation import has_class_load_bypass
        result = ResultModel(
            task_id="t",
            bypass_signals=["ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl"],
        )
        assert has_class_load_bypass(result) is True

    def test_bypass_requires_known_signal_in_bypass_signals(self):
        from ..services.escalation import has_class_load_bypass
        # Arbitrary strings do NOT count as bypass evidence
        result = ResultModel(task_id="t", bypass_signals=["custom-bypass-signal"])
        assert has_class_load_bypass(result) is False

    def test_bypass_detected_with_recognized_signal(self):
        from ..services.escalation import has_class_load_bypass
        result = ResultModel(
            task_id="t",
            bypass_signals=["ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl"],
        )
        assert has_class_load_bypass(result) is True

    def test_no_bypass_when_bypass_signals_empty(self):
        from ..services.escalation import has_class_load_bypass
        result = ResultModel(task_id="t", bypass_signals=[], findings=[], failure_reason="")
        assert has_class_load_bypass(result) is False

    # -------------------------------------------------------------------
    # has_class_load_bypass: findings text scan
    # -------------------------------------------------------------------

    def test_bypass_detected_via_findings_classnotfoundexception(self):
        from ..services.escalation import has_class_load_bypass
        result = ResultModel(
            task_id="t",
            findings=[{"type": "error", "message": "java.lang.ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl"}],
        )
        assert has_class_load_bypass(result) is True

    def test_bypass_detected_via_findings_gadget_chain(self):
        from ..services.escalation import has_class_load_bypass
        result = ResultModel(
            task_id="t",
            findings=[{"observation": "org.apache.commons.collections.Transformer loaded"}],
        )
        assert has_class_load_bypass(result) is True

    # -------------------------------------------------------------------
    # has_class_load_bypass: failure_reason scan
    # -------------------------------------------------------------------

    def test_bypass_detected_via_failure_reason(self):
        from ..services.escalation import has_class_load_bypass
        result = ResultModel(
            task_id="t",
            failure_reason="Caused by: java.lang.ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl",
        )
        assert has_class_load_bypass(result) is True

    def test_no_bypass_for_unrelated_failure_reason(self):
        from ..services.escalation import has_class_load_bypass
        result = ResultModel(task_id="t", failure_reason="Connection refused: localhost:8080")
        assert has_class_load_bypass(result) is False

    # -------------------------------------------------------------------
    # should_confirm_bypass: conditions
    # -------------------------------------------------------------------

    def test_confirm_bypass_true_for_whitebox_with_bypass_signal(self):
        from ..services.escalation import should_confirm_bypass
        run = self._wb_run()
        result = ResultModel(task_id="t", status="failed", bypass_signals=["ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl"])
        assert should_confirm_bypass(run, result) is True

    def test_confirm_bypass_true_for_blackbox_with_bypass_signal(self):
        from ..services.escalation import should_confirm_bypass
        run = self._bb_run()
        result = ResultModel(task_id="t", status="failed", bypass_signals=["jndi lookup triggered"])
        assert should_confirm_bypass(run, result) is True

    def test_confirm_bypass_false_when_verdict_rejected(self):
        from ..services.escalation import should_confirm_bypass
        run = self._wb_run()
        result = ResultModel(task_id="t", status="failed", verdict="rejected",
                             bypass_signals=["ClassNotFoundException"])
        assert should_confirm_bypass(run, result) is False

    def test_confirm_bypass_false_when_park_case_action(self):
        from ..services.escalation import should_confirm_bypass
        run = self._wb_run()
        result = ResultModel(task_id="t", status="failed",
                             bypass_signals=["ClassNotFoundException"],
                             suggested_next_action="park_case")
        assert should_confirm_bypass(run, result) is False

    def test_confirm_bypass_false_for_deploy_phase(self):
        from ..services.escalation import should_confirm_bypass
        run = RunModel(run_id="r", case_id="c", phase="deploy", task_id="t")
        result = ResultModel(task_id="t", bypass_signals=["ClassNotFoundException"])
        assert should_confirm_bypass(run, result) is False

    # -------------------------------------------------------------------
    # verdict_from_result: bypass path
    # -------------------------------------------------------------------

    def test_verdict_bypass_signals_elevate_to_confirmed(self):
        from ..services.escalation import verdict_from_result
        result = ResultModel(task_id="t", bypass_signals=["ClassNotFoundException"])
        assert verdict_from_result(result) == "confirmed"

    def test_verdict_explicit_wins_over_bypass(self):
        from ..services.escalation import verdict_from_result
        result = ResultModel(task_id="t", verdict="rejected",
                             bypass_signals=["ClassNotFoundException"])
        assert verdict_from_result(result) == "rejected"

    def test_verdict_no_bypass_no_verdict_failed_is_inconclusive(self):
        from ..services.escalation import verdict_from_result
        result = ResultModel(task_id="t", status="failed")
        assert verdict_from_result(result) == "inconclusive"

    # -------------------------------------------------------------------
    # Full state machine: bypass → confirmed terminal
    # -------------------------------------------------------------------

    def test_state_machine_confirms_via_bypass_signal(self):
        """status=failed + bypass_signals → case confirmed, action=terminate."""
        case = _case(state="testing")
        run = self._wb_run()
        result = ResultModel(
            task_id="validate-whitebox-abc",
            status="failed",
            bypass_signals=["ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl"],
            suggested_next_action="terminate_case",
        )
        step = consume_result(case, run, result)
        assert case.state == "confirmed"
        assert step.action == "terminate"

    def test_state_machine_bypass_note_appended(self):
        """Bypass confirmation should leave a note on the case."""
        case = _case(state="testing")
        run = self._wb_run()
        result = ResultModel(
            task_id="validate-whitebox-abc",
            status="failed",
            bypass_signals=["gadget chain executed"],
        )
        consume_result(case, run, result)
        assert any("defense-bypass" in note for note in case.notes)

    def test_state_machine_bypass_only_in_validate_phase(self):
        """Deploy phase result with bypass_signals should NOT trigger bypass confirm."""
        case = _case(state="new")
        run = RunModel(
            run_id="run-d-bypass",
            case_id="TEST-001",
            phase="deploy",
            task_id="deploy-execution-abc",
            task_type="deployment-execution",
        )
        result = ResultModel(
            task_id="deploy-execution-abc",
            status="failed",
            deploy_failure_category="env-failure",
            bypass_signals=["ClassNotFoundException"],  # should be ignored in deploy
        )
        consume_result(case, run, result)
        assert case.state != "confirmed"

    def test_result_model_bypass_signals_roundtrip(self):
        """bypass_signals survives to_dict / from_dict roundtrip."""
        original = ResultModel(
            task_id="t",
            bypass_signals=["ClassNotFoundException: com.sun.rowset.JdbcRowSetImpl", "jndi lookup triggered"],
        )
        restored = ResultModel.from_dict(original.to_dict())
        assert restored.bypass_signals == original.bypass_signals
        assert restored.has_bypass_signals() is True

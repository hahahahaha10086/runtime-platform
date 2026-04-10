"""
Tests for orchestrator/services/escalation.py

Covers:
  - deploy failure classification (all four categories)
  - deploy retry/park/reject decision
  - validate: blackbox escalation to whitebox
  - validate: whitebox -> manual-review (explicit + retry exhaustion)
  - validate: whitebox -> park on inconclusive
  - validate: whitebox confirm / reject terminal decisions
  - verdict_from_result: explicit field takes priority, fallback inference
"""
from __future__ import annotations

import pytest

from ..models.result import ResultModel
from ..models.run import RunModel
from ..services.escalation import (
    deploy_should_park,
    deploy_should_recover,
    deploy_should_reject,
    deploy_should_retarget,
    deploy_should_retry,
    deploy_should_switch_strategy,
    should_confirm_whitebox,
    should_escalate_to_whitebox,
    should_park_case,
    should_reject_whitebox,
    should_request_manual_review,
    verdict_from_result,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _deploy_run(retry_count: int = 0) -> RunModel:
    return RunModel(
        run_id="run-test",
        case_id="TEST-001",
        phase="deploy",
        task_type="deployment-execution",
        retry_count=retry_count,
    )


def _blackbox_run(retry_count: int = 0) -> RunModel:
    return RunModel(
        run_id="run-test",
        case_id="TEST-001",
        phase="validate",
        task_type="blackbox-verification",
        retry_count=retry_count,
    )


def _whitebox_run(retry_count: int = 0) -> RunModel:
    return RunModel(
        run_id="run-test",
        case_id="TEST-001",
        phase="validate",
        task_type="whitebox-analysis",
        retry_count=retry_count,
    )


def _result(**kwargs) -> ResultModel:
    defaults = {
        "task_id": "task-test",
        "status": "failed",
        "failure_reason": "test failure",
    }
    defaults.update(kwargs)
    return ResultModel(**defaults)


# ---------------------------------------------------------------------------
# Deploy: unrecoverable
# ---------------------------------------------------------------------------

class TestDeployUnrecoverable:
    def test_should_reject(self):
        assert deploy_should_reject(_deploy_run(), _result(deploy_failure_category="unrecoverable"))

    def test_should_not_retry(self):
        assert not deploy_should_retry(_deploy_run(), _result(deploy_failure_category="unrecoverable"))

    def test_should_not_park(self):
        # reject takes precedence; park is not also True
        assert not deploy_should_park(_deploy_run(), _result(deploy_failure_category="unrecoverable"))


# ---------------------------------------------------------------------------
# Deploy: precondition-not-met
# ---------------------------------------------------------------------------

class TestDeployPreconditionNotMet:
    def test_parks_immediately(self):
        assert deploy_should_park(_deploy_run(retry_count=0), _result(deploy_failure_category="precondition-not-met"))

    def test_does_not_reject(self):
        assert not deploy_should_reject(_deploy_run(), _result(deploy_failure_category="precondition-not-met"))

    def test_does_not_retry(self):
        assert not deploy_should_retry(_deploy_run(), _result(deploy_failure_category="precondition-not-met"))


# ---------------------------------------------------------------------------
# Deploy: env-failure / strategy-failure (recoverable)
# ---------------------------------------------------------------------------

class TestDeployRecoverable:
    @pytest.mark.parametrize("category", ["env-failure", "strategy-failure"])
    def test_retries_while_budget_remains(self, category):
        run = _deploy_run(retry_count=2)
        assert deploy_should_retry(run, _result(deploy_failure_category=category))

    @pytest.mark.parametrize("category", ["env-failure", "strategy-failure"])
    def test_parks_when_budget_exhausted(self, category):
        # DEPLOY_RETRY_LIMIT = 3, so retry_count=3 means the budget is exhausted.
        run = _deploy_run(retry_count=3)
        assert deploy_should_park(run, _result(deploy_failure_category=category))
        assert not deploy_should_retry(run, _result(deploy_failure_category=category))

    def test_switch_strategy_on_strategy_failure(self):
        result = _result(deploy_failure_category="strategy-failure")
        assert deploy_should_switch_strategy(result)

    def test_switch_strategy_via_explicit_action(self):
        result = _result(deploy_failure_category="env-failure", suggested_next_action="switch_deploy_strategy")
        assert deploy_should_switch_strategy(result)

    def test_no_switch_strategy_on_env_failure(self):
        result = _result(deploy_failure_category="env-failure")
        assert not deploy_should_switch_strategy(result)

    def test_no_reject_on_recoverable(self):
        result = _result(deploy_failure_category="env-failure")
        assert not deploy_should_reject(_deploy_run(), result)


class TestDeployRetargetAndRecovery:
    def test_target_mismatch_triggers_retarget(self):
        result = _result(deploy_failure_category="target-mismatch")
        assert deploy_should_retarget(result)
        assert not deploy_should_park(_deploy_run(), result)
        assert not deploy_should_retry(_deploy_run(), result)

    def test_explicit_select_action_triggers_retarget(self):
        result = _result(
            deploy_failure_category="env-failure",
            suggested_next_action="select_deploy_target",
        )
        assert deploy_should_retarget(result)
        assert not deploy_should_park(_deploy_run(), result)

    def test_recoverable_stopped_deployment_triggers_recover(self):
        result = _result(deploy_failure_category="recoverable-stopped-deployment")
        assert deploy_should_recover(result)
        assert not deploy_should_park(_deploy_run(), result)
        assert not deploy_should_retry(_deploy_run(), result)

    def test_explicit_recover_action_triggers_recover(self):
        result = _result(
            deploy_failure_category="env-failure",
            suggested_next_action="recover_deployment",
        )
        assert deploy_should_recover(result)
        assert not deploy_should_park(_deploy_run(), result)


# ---------------------------------------------------------------------------
# Deploy: succeeded
# ---------------------------------------------------------------------------

class TestDeploySuccess:
    def test_no_retry_on_success(self):
        result = _result(status="succeeded", failure_reason="")
        assert not deploy_should_retry(_deploy_run(), result)

    def test_no_park_on_success(self):
        result = _result(status="succeeded", failure_reason="")
        assert not deploy_should_park(_deploy_run(), result)

    def test_no_reject_on_success(self):
        result = _result(status="succeeded", failure_reason="")
        assert not deploy_should_reject(_deploy_run(), result)


# ---------------------------------------------------------------------------
# Validate: blackbox escalation
# ---------------------------------------------------------------------------

class TestBlackboxEscalation:
    @pytest.mark.parametrize("status", ["failed", "inconclusive", "blocked"])
    def test_escalates_after_retry_limit(self, status):
        # BLACKBOX_RETRY_LIMIT = 3, so retry_count=3 means the budget is exhausted.
        run = _blackbox_run(retry_count=3)
        result = _result(status=status, suggested_next_action="retry_with_adjustment")
        assert should_escalate_to_whitebox(run, result)

    def test_escalates_via_explicit_action(self):
        run = _blackbox_run(retry_count=0)
        result = _result(status="inconclusive", suggested_next_action="escalate_to_whitebox")
        assert should_escalate_to_whitebox(run, result)

    def test_does_not_escalate_before_limit(self):
        run = _blackbox_run(retry_count=0)
        result = _result(status="failed", suggested_next_action="retry_with_adjustment")
        assert not should_escalate_to_whitebox(run, result)

    def test_does_not_escalate_on_success(self):
        run = _blackbox_run(retry_count=2)
        result = _result(status="succeeded", failure_reason="")
        assert not should_escalate_to_whitebox(run, result)

    def test_whitebox_run_does_not_escalate_itself(self):
        run = _whitebox_run(retry_count=2)
        result = _result(status="failed")
        assert not should_escalate_to_whitebox(run, result)


# ---------------------------------------------------------------------------
# Validate: whitebox manual-review
# ---------------------------------------------------------------------------

class TestWhiteboxManualReview:
    def test_explicit_request(self):
        run = _whitebox_run(retry_count=0)
        result = _result(status="inconclusive", suggested_next_action="request_manual_review")
        assert should_request_manual_review(run, result)

    def test_auto_trigger_on_retry_exhaustion(self):
        # WHITEBOX_RETRY_LIMIT = 2, so retry_count=2 means the budget is exhausted.
        run = _whitebox_run(retry_count=2)
        result = _result(status="failed", suggested_next_action="retry_with_adjustment")
        assert should_request_manual_review(run, result)

    def test_does_not_trigger_before_limit(self):
        run = _whitebox_run(retry_count=0)
        result = _result(status="inconclusive", suggested_next_action="retry_with_adjustment")
        assert not should_request_manual_review(run, result)

    def test_blackbox_run_never_triggers_manual_review(self):
        run = _blackbox_run(retry_count=5)
        result = _result(status="inconclusive", suggested_next_action="request_manual_review")
        assert not should_request_manual_review(run, result)


# ---------------------------------------------------------------------------
# Validate: park_case
# ---------------------------------------------------------------------------

class TestParkCase:
    def test_explicit_park(self):
        run = _whitebox_run()
        result = _result(status="failed", suggested_next_action="park_case")
        assert should_park_case(run, result)

    def test_auto_park_on_whitebox_inconclusive(self):
        run = _whitebox_run()
        result = _result(status="inconclusive", verdict="inconclusive", suggested_next_action="retry_with_adjustment")
        assert should_park_case(run, result)

    def test_blackbox_does_not_auto_park_on_inconclusive(self):
        run = _blackbox_run()
        result = _result(status="inconclusive", verdict="inconclusive")
        assert not should_park_case(run, result)


# ---------------------------------------------------------------------------
# Validate: whitebox confirm / reject terminal decisions
# ---------------------------------------------------------------------------

class TestWhiteboxTerminal:
    def test_confirm_whitebox(self):
        run = _whitebox_run()
        result = _result(status="succeeded", failure_reason="", suggested_next_action="terminate_case")
        assert should_confirm_whitebox(run, result)

    def test_confirm_requires_whitebox_run(self):
        run = _blackbox_run()
        result = _result(status="succeeded", failure_reason="", suggested_next_action="terminate_case")
        assert not should_confirm_whitebox(run, result)

    def test_reject_whitebox(self):
        run = _whitebox_run()
        result = _result(status="failed", verdict="rejected", suggested_next_action="terminate_case")
        assert should_reject_whitebox(run, result)

    def test_reject_requires_rejected_verdict(self):
        run = _whitebox_run()
        result = _result(status="failed", verdict="inconclusive", suggested_next_action="terminate_case")
        assert not should_reject_whitebox(run, result)

    def test_reject_requires_whitebox_run(self):
        run = _blackbox_run()
        result = _result(status="failed", verdict="rejected", suggested_next_action="terminate_case")
        assert not should_reject_whitebox(run, result)


# ---------------------------------------------------------------------------
# verdict_from_result
# ---------------------------------------------------------------------------

class TestVerdictFromResult:
    @pytest.mark.parametrize("v", ["confirmed", "likely", "inconclusive", "rejected"])
    def test_explicit_verdict_wins(self, v):
        result = _result(status="succeeded", failure_reason="", verdict=v)
        assert verdict_from_result(result) == v

    def test_infers_likely_from_success(self):
        result = _result(status="succeeded", failure_reason="", verdict="")
        assert verdict_from_result(result) == "likely"

    def test_infers_inconclusive_from_failed(self):
        result = _result(status="failed", verdict="")
        assert verdict_from_result(result) == "inconclusive"

    def test_infers_inconclusive_from_blocked(self):
        result = _result(status="blocked", verdict="")
        assert verdict_from_result(result) == "inconclusive"

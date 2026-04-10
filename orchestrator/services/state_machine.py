from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..utils.timestamps import iso_now
from .escalation import (
    deploy_should_park,
    deploy_should_recover,
    deploy_should_reject,
    deploy_should_retarget,
    deploy_should_retry,
    deploy_should_switch_strategy,
    should_confirm_bypass,
    should_confirm_whitebox,
    should_escalate_to_whitebox,
    should_park_case,
    should_reject_whitebox,
    should_request_manual_review,
    verdict_from_result,
)


TERMINAL_CASE_STATES = {"confirmed", "rejected", "manual-review", "parked"}


@dataclass(slots=True)
class NextStep:
    action: str
    run: RunModel | None = None


def create_initial_run(case: CaseModel) -> RunModel:
    return RunModel(
        run_id=build_run_id(),
        case_id=case.case_id,
        task_id=build_task_id("deploy", "project-understanding"),
        phase="deploy",
        task_type="project-understanding",
        status="pending",
        retry_scope="deploy",
        started_at=iso_now(),
    )


def decide_next_step(
    case: CaseModel,
    current_run: RunModel | None,
    deployment_context: DeploymentContextModel | None,
) -> NextStep:
    if case.state in TERMINAL_CASE_STATES:
        return NextStep(action="terminate", run=current_run)

    if current_run is None:
        return NextStep(action="issue_instruction", run=create_initial_run(case))

    if current_run.status == "waiting_for_agent":
        return NextStep(action="await_result", run=current_run)

    if case.state in {"new", "triaged"}:
        if deployment_context and deployment_context.is_env_ready():
            case.set_state("env-ready")
            # Library/whitebox projects bypass network probing — force whitebox escalation.
            if deployment_context.is_library_mode() and case.escalation_level not in {"whitebox"}:
                case.escalation_level = "whitebox"
            return NextStep(action="issue_instruction", run=new_validate_run(case, current_run))
        case.set_state("triaged")
        return NextStep(action="issue_instruction", run=new_deploy_run(case, current_run))

    if case.state in {"env-ready", "testing"}:
        return NextStep(action="issue_instruction", run=new_validate_run(case, current_run))

    return NextStep(action="terminate", run=current_run)


def consume_result(case: CaseModel, run: RunModel, result: ResultModel) -> NextStep:
    case.last_result_status = result.status
    run.status = "consumed"
    run.finished_at = iso_now()

    if run.phase == "deploy":
        return _consume_deploy_result(case, run, result)

    if run.phase == "validate":
        return _consume_validate_result(case, run, result)

    return NextStep(action="completed", run=run)


# ---------------------------------------------------------------------------
# Deploy result consumption
# ---------------------------------------------------------------------------

def _consume_deploy_result(case: CaseModel, run: RunModel, result: ResultModel) -> NextStep:
    # Persist failure category for context
    if result.deploy_failure_category:
        case.deploy_failure_category = result.deploy_failure_category

    if result.status == "succeeded":
        if result.suggested_next_action == "proceed_to_validation":
            case.set_state("env-ready")
        else:
            case.set_state("triaged")
        return NextStep(action="completed", run=run)

    # --- deploy failed ---
    run.retry_count += 1
    case.increment_retry()

    if deploy_should_reject(run, result):
        case.set_state("rejected")
        case.set_verdict("rejected")
        case.notes.append(f"deploy rejected: {result.failure_reason or result.deploy_failure_category}")
        return NextStep(action="terminate", run=run)

    # Recover / Retarget branches come before park so they are never swallowed.
    if deploy_should_recover(result):
        case.set_state("triaged")
        case.notes.append(
            f"deploy stopped-but-recoverable: scheduling recovery run "
            f"({result.failure_reason or 'recoverable-stopped-deployment'})"
        )
        return NextStep(action="completed", run=run)

    if deploy_should_retarget(result):
        case.set_state("triaged")
        case.notes.append(
            f"deploy target mismatch: scheduling retarget run "
            f"({result.failure_reason or result.deploy_failure_category})"
        )
        return NextStep(action="completed", run=run)

    if deploy_should_park(run, result):
        case.set_state("parked")
        case.notes.append(f"deploy parked: {result.failure_reason or result.deploy_failure_category}")
        return NextStep(action="terminate", run=run)

    if deploy_should_switch_strategy(result):
        case.notes.append("deploy strategy switch requested")

    return NextStep(action="completed", run=run)


# ---------------------------------------------------------------------------
# Validate result consumption
# ---------------------------------------------------------------------------

def _consume_validate_result(case: CaseModel, run: RunModel, result: ResultModel) -> NextStep:
    case.set_state("testing")

    # Persist access type from agent if provided
    if result.access_type:
        case.access_type = result.access_type

    # Update verdict from structured result
    derived_verdict = verdict_from_result(result)
    case.set_verdict(derived_verdict)

    if result.status == "succeeded":
        if result.suggested_next_action == "terminate_case":
            case.set_state("confirmed")
            case.set_verdict("confirmed")
            return NextStep(action="terminate", run=run)
        # Partial success — keep testing
        return NextStep(action="completed", run=run)

    # --- failed / inconclusive / blocked ---
    run.retry_count += 1
    case.increment_retry()

    # --- manual review check (whitebox only) ---
    if should_request_manual_review(run, result):
        case.set_state("manual-review")
        run.escalation_level = "manual-review"
        return NextStep(action="terminate", run=run)

    # --- park check ---
    if should_park_case(run, result):
        case.set_state("parked")
        return NextStep(action="terminate", run=run)

    # Phase 3: defense-perimeter bypass is sufficient for confirmed.
    # Class-load success / gadget-chain trigger proves the vulnerability exists
    # even when end-of-chain execution is blocked by JDK mitigations.
    if should_confirm_bypass(run, result):
        case.set_state("confirmed")
        case.set_verdict("confirmed")
        case.notes.append("confirmed via defense-bypass signal (class-load / gadget-trigger)")
        return NextStep(action="terminate", run=run)

    # Whitebox terminal decisions
    if should_confirm_whitebox(run, result):
        case.set_state("confirmed")
        case.set_verdict("confirmed")
        return NextStep(action="terminate", run=run)

    if should_reject_whitebox(run, result):
        case.set_state("rejected")
        case.set_verdict("rejected")
        return NextStep(action="terminate", run=run)

    # Escalate blackbox → whitebox if warranted
    if should_escalate_to_whitebox(run, result):
        case.escalation_level = "whitebox"
        run.escalation_level = "whitebox"

    return NextStep(action="completed", run=run)


# ---------------------------------------------------------------------------
# Run constructors
# ---------------------------------------------------------------------------

def new_deploy_run(case: CaseModel, previous_run: RunModel) -> RunModel:
    return RunModel(
        run_id=build_run_id(),
        case_id=case.case_id,
        task_id=build_task_id("deploy", "deployment-execution"),
        phase="deploy",
        task_type="deployment-execution",
        status="pending",
        retry_count=previous_run.retry_count,
        retry_scope="deploy",
        escalation_level=previous_run.escalation_level,
        started_at=iso_now(),
    )


def new_validate_run(case: CaseModel, previous_run: RunModel) -> RunModel:
    task_type = "whitebox-analysis" if case.escalation_level == "whitebox" else "blackbox-verification"
    retry_scope = "whitebox" if task_type == "whitebox-analysis" else "blackbox"
    escalation_level = "whitebox" if task_type == "whitebox-analysis" else "blackbox"
    return RunModel(
        run_id=build_run_id(),
        case_id=case.case_id,
        task_id=build_task_id("validate", task_type),
        phase="validate",
        task_type=task_type,
        status="pending",
        retry_count=previous_run.retry_count,
        retry_scope=retry_scope,
        escalation_level=escalation_level,
        started_at=iso_now(),
    )


# ---------------------------------------------------------------------------
# ID helpers
# ---------------------------------------------------------------------------

def build_run_id() -> str:
    return f"run-{uuid4().hex[:8]}"


def build_task_id(phase: str, task_type: str) -> str:
    return f"{phase}-{task_type}-{uuid4().hex[:8]}"

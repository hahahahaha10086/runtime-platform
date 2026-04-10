from __future__ import annotations

import logging
from pathlib import Path

from ..models.result import ResultModel
from ..models.run import RunModel
from ..utils.errors import ContractValidationError, MissingResultError, TaskMismatchError
from .persistence import load_result

logger = logging.getLogger(__name__)

ALLOWED_STATUS = {"succeeded", "failed", "blocked", "inconclusive"}
ALLOWED_ACTIONS = {
    "retry_same_phase",
    "retry_with_adjustment",
    "switch_deploy_strategy",
    "select_deploy_target",
    "recover_deployment",
    "proceed_to_validation",
    "escalate_to_whitebox",
    "request_manual_review",
    "park_case",
    "terminate_case",
}

# ---------------------------------------------------------------------------
# Phase 4: Flexible Schema Sanitization
#
# When an Agent returns a result with missing non-critical fields, rather than
# rejecting outright, we auto-fill safe defaults so the orchestration cycle
# can continue.  This prevents dead-lock caused by minor schema omissions.
# ---------------------------------------------------------------------------

_SUMMARY_FALLBACKS = {
    "succeeded": "验证轮次完成（summary 字段由系统兜底补全）",
    "failed":    "本轮验证未通过（summary 字段由系统兜底补全）",
    "inconclusive": "本轮验证结论不明（summary 字段由系统兜底补全）",
    "blocked":   "本轮验证被阻断（summary 字段由系统兜底补全）",
}

_FAILURE_REASON_FALLBACK = (
    "Agent 未提供 failure_reason；系统兜底填充。"
    "请在下一轮补充实际失败原因。"
)


def sanitize_result(result: ResultModel) -> ResultModel:
    """
    Phase 4 柔性补全：对缺失的非核心字段填入兜底值，防止合约校验挂起。

    Rules (in priority order):
    1. summary missing       → fallback based on status
    2. failure_reason missing when status is failed/blocked/inconclusive
                             → generic fallback string
    3. confidence out of [0, 1] → clamp to valid range
    4. suggested_next_action unknown → strip it (let state machine decide)

    Does NOT auto-fill task_id (that would mask real identity problems).
    Does NOT auto-fill status (a missing status is a genuine error).
    """
    changed: list[str] = []

    # 1. summary
    if not result.summary.strip():
        result.summary = _SUMMARY_FALLBACKS.get(result.status, "验证轮次完成")
        changed.append("summary")

    # 2. failure_reason
    if (
        result.status in {"failed", "blocked", "inconclusive"}
        and not result.failure_reason.strip()
    ):
        result.failure_reason = _FAILURE_REASON_FALLBACK
        changed.append("failure_reason")

    # 3. confidence clamping
    if not 0.0 <= result.confidence <= 1.0:
        original = result.confidence
        result.confidence = max(0.0, min(1.0, result.confidence))
        changed.append(f"confidence ({original:.3f} → {result.confidence:.3f})")

    # 4. unknown suggested_next_action
    if result.suggested_next_action and result.suggested_next_action not in ALLOWED_ACTIONS:
        changed.append(f"suggested_next_action (stripped: {result.suggested_next_action!r})")
        result.suggested_next_action = ""

    if changed:
        logger.warning(
            "result_loader: sanitized fields for task %r: %s",
            result.task_id,
            ", ".join(changed),
        )

    return result


def load_and_validate_result(path: str | Path, active_run: RunModel) -> ResultModel:
    target = Path(path)
    if not target.exists():
        raise MissingResultError(f"Result file not found: {target}")

    result = load_result(target)
    if result.task_id != active_run.task_id:
        raise TaskMismatchError(
            f"Result task_id {result.task_id!r} does not match active task {active_run.task_id!r}"
        )

    # Phase 4: attempt schema sanitization before strict validation
    result = sanitize_result(result)

    if result.status not in ALLOWED_STATUS:
        raise ContractValidationError(
            f"Result status must be one of {sorted(ALLOWED_STATUS)}"
        )
    # NOTE: confidence was already clamped by sanitize_result().
    # This guard is defensive redundancy — kept as a safety net in case
    # sanitize_result() is removed or bypassed in the future.
    if not 0.0 <= result.confidence <= 1.0:
        raise ContractValidationError("Result confidence must be within [0, 1]")
    if not isinstance(result.findings, list) or not isinstance(result.evidence, list):
        raise ContractValidationError("Result findings and evidence must be arrays")
    if not isinstance(result.output_files, list):
        raise ContractValidationError("Result output_files must be an array")
    if any(not isinstance(item, dict) for item in result.findings):
        raise ContractValidationError("Result findings items must be objects")
    if any(not isinstance(item, dict) for item in result.evidence):
        raise ContractValidationError("Result evidence items must be objects")
    if any(not isinstance(item, str) for item in result.output_files):
        raise ContractValidationError("Result output_files items must be strings")
    # NOTE: unknown suggested_next_action was already stripped to "" by sanitize_result().
    # This guard is defensive redundancy for direct callers that bypass sanitize_result().
    if result.suggested_next_action and result.suggested_next_action not in ALLOWED_ACTIONS:
        raise ContractValidationError(
            f"Result suggested_next_action must be one of {sorted(ALLOWED_ACTIONS)}"
        )
    if result.status in {"failed", "blocked", "inconclusive"} and not result.failure_reason:
        raise ContractValidationError(
            "Result failure_reason is required when status is failed, blocked, or inconclusive"
        )
    _validate_phase_specific_contract(active_run, result)
    return result


def _validate_phase_specific_contract(active_run: RunModel, result: ResultModel) -> None:
    if active_run.phase != "validate":
        return

    if active_run.task_type == "whitebox-analysis":
        _validate_whitebox_contract(result)
        return

    if result.status == "succeeded" and result.suggested_next_action == "escalate_to_whitebox":
        raise ContractValidationError(
            "Blackbox success cannot escalate to whitebox in the same result"
        )


def _validate_whitebox_contract(result: ResultModel) -> None:
    if result.status == "succeeded":
        if result.suggested_next_action != "terminate_case":
            raise ContractValidationError(
                "Whitebox success must use suggested_next_action=terminate_case"
            )
        return

    if result.status in {"failed", "blocked", "inconclusive"}:
        allowed = {"request_manual_review", "terminate_case", "park_case"}
        if result.suggested_next_action not in allowed:
            raise ContractValidationError(
                f"Whitebox non-success results must use suggested_next_action in {sorted(allowed)}"
            )
        return

    raise ContractValidationError(
        "Whitebox results must be succeeded, failed, blocked, or inconclusive"
    )


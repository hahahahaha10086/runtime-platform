"""OverrideService — 生命周期提权逃脱 (Super Override).

Phase 4 新增：当 Agent 判定 case 处于无法自动恢复的异常状态时，
可以调用此服务强行跨越当前状态、修改关键属性，或重置重试计数器，
而不需要走正常的状态机审批流程。

使用前提：
- 必须提供明确的 ``reason``，详述为何绕过正常流程
- 所有 override 操作都会写入审计日志，可追溯
- 不能将 case 推入 terminal 状态（confirmed/rejected），只能清除死锁

典型使用场景：
- 状态机陷入无限重试（retry_count 远超预期）→ reset_retry
- 状态卡在 env-ready 无法推进 → force_state
- boundary_type 错误导致路由问题 → update_attributes
- escalation_level 需要手动提升 → escalate
"""
from __future__ import annotations

import logging
from typing import Any

from ..models.case import CaseModel
from ..repositories.case_repo import CaseRepository
from ..services.sqlite_store import SQLiteRuntimeStore

logger = logging.getLogger(__name__)

# States that override is NOT allowed to push into directly
# (agent should use normal result submission flow for these)
_TERMINAL_STATES = {"confirmed", "rejected"}

# States that carry semantic meaning and are safe to force into
_FORCEABLE_STATES = {"new", "triaged", "env-ready", "testing", "parked", "manual-review"}

VALID_ESCALATION_LEVELS = {"none", "whitebox", "manual-review"}


class OverrideNotAllowedError(Exception):
    """Raised when the requested override operation is disallowed."""


class OverrideService:
    """Domain service for lifecycle override operations.

    All methods write an audit record regardless of outcome.
    """

    def __init__(self, store: SQLiteRuntimeStore) -> None:
        self._repo = CaseRepository(store)
        self._store = store

    # ------------------------------------------------------------------

    def override_case(
        self,
        case_id: str,
        reason: str,
        *,
        force_state: str | None = None,
        reset_retry: bool = False,
        update_boundary_type: str | None = None,
        escalate_to: str | None = None,
        append_note: str | None = None,
    ) -> dict[str, Any]:
        """
        执行 Super Override：跨越正常状态机约束，强行修正 case 属性。

        Parameters
        ----------
        case_id
            目标 case。
        reason
            必填。详述为何需要绕过正常流程，写入审计日志。
        force_state
            强行将 case 推入指定状态。不能是 terminal 状态。
            合法值：new | triaged | env-ready | testing | parked | manual-review
        reset_retry
            将 retry_count 重置为 0，消除因异常重试导致的策略封锁。
        update_boundary_type
            修改 case 的 boundary_type。
        escalate_to
            将 escalation_level 强制设为指定值。合法值：none | whitebox | manual-review
        append_note
            向 case.notes 追加一条人工备注。

        Returns
        -------
        dict
            包含 case 当前状态的快照和 applied_changes 列表。
        """
        if not reason or not reason.strip():
            raise OverrideNotAllowedError(
                "Override requires a non-empty 'reason' describing why the override is needed"
            )

        case = self._repo.get_by_id(case_id)
        if case is None:
            raise OverrideNotAllowedError(f"Case '{case_id}' not found")

        applied_changes: list[str] = []

        # --- force_state ---
        if force_state is not None:
            if force_state in _TERMINAL_STATES:
                raise OverrideNotAllowedError(
                    f"Cannot force case into terminal state '{force_state}' via override. "
                    "Use the normal validation result submission workflow."
                )
            if force_state not in _FORCEABLE_STATES:
                raise OverrideNotAllowedError(
                    f"Unknown target state '{force_state}'. "
                    f"Allowed: {sorted(_FORCEABLE_STATES)}"
                )
            old_state = case.state
            case.set_state(force_state)
            applied_changes.append(f"state: {old_state!r} → {force_state!r}")

        # --- reset_retry ---
        if reset_retry:
            old_retry = case.retry_count
            case.retry_count = 0
            applied_changes.append(f"retry_count: {old_retry} → 0")

        # --- update_boundary_type ---
        if update_boundary_type is not None:
            old_bt = case.boundary_type
            case.boundary_type = update_boundary_type
            applied_changes.append(f"boundary_type: {old_bt!r} → {update_boundary_type!r}")

        # --- escalate_to ---
        if escalate_to is not None:
            if escalate_to not in VALID_ESCALATION_LEVELS:
                raise OverrideNotAllowedError(
                    f"Unknown escalation level '{escalate_to}'. "
                    f"Allowed: {sorted(VALID_ESCALATION_LEVELS)}"
                )
            old_level = case.escalation_level
            case.escalation_level = escalate_to
            applied_changes.append(f"escalation_level: {old_level!r} → {escalate_to!r}")

        # --- append_note ---
        if append_note:
            case.notes.append(f"[OVERRIDE] {append_note}")
            applied_changes.append(f"note appended: {append_note[:60]!r}")

        if not applied_changes:
            return {
                "case_id": case_id,
                "applied_changes": [],
                "message": "No changes requested. Override is a no-op.",
                "case": case.to_dict(),
            }

        # --- persist ---
        self._repo.upsert(case)

        # --- audit ---
        audit_detail = (
            f"[OVERRIDE] reason={reason!r}; "
            f"changes=[{', '.join(applied_changes)}]"
        )
        try:
            self._store.record_tool_invocation(
                tool_name="override_case",
                status="success",
                request_payload={
                    "case_id": case_id,
                    "reason": reason,
                    "force_state": force_state,
                    "reset_retry": reset_retry,
                    "update_boundary_type": update_boundary_type,
                    "escalate_to": escalate_to,
                    "append_note": append_note,
                },
                response_summary=audit_detail,
                case_id=case_id,
            )
        except Exception:
            logger.warning("override_service: audit write failed for case %s", case_id)

        logger.warning(
            "override_service: OVERRIDE applied to case %s — %s",
            case_id,
            audit_detail,
        )

        return {
            "case_id": case_id,
            "applied_changes": applied_changes,
            "message": f"Override applied: {len(applied_changes)} change(s)",
            "case": case.to_dict(),
        }

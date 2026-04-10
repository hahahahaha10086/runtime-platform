from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from orchestrator.services.override_service import (
    OverrideNotAllowedError,
    OverrideService,
)
from orchestrator.services.sqlite_store import get_default_store


def register_override_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def override_case(
        case_id: str,
        reason: str,
        force_state: str = "",
        reset_retry: bool = False,
        update_boundary_type: str = "",
        escalate_to: str = "",
        append_note: str = "",
    ) -> dict[str, Any]:
        """
        [Super Override] 跨越状态机约束，强行修正 case 属性，用于解除死锁状态。

        当 Agent 判定 case 处于无法自动恢复的异常状态时（如无限重试、错误的
        boundary_type 导致路由失败、escalation_level 需要手动提升），可以调用
        此工具直接修正，而不用等待正常流程逐步推进。

        **所有操作均会写入审计日志，risk 较高，请谨慎使用。**

        参数说明
        --------
        case_id
            目标 case ID。
        reason
            必填。必须清楚描述为什么需要绕过正常流程，例如：
            "retry_count 已达 12 次，远超正常预期，怀疑状态机陷入死循环，
            重置重试计数并将状态回退到 triaged 以重新路由。"
        force_state
            强行推入的目标状态（可选）。
            合法值：new | triaged | env-ready | testing | parked | manual-review
            注意：不能推入 confirmed / rejected（请提交正常验证结果）。
        reset_retry
            是否将 retry_count 重置为 0（可选，默认 False）。
        update_boundary_type
            修改 boundary_type（可选），例如从 "remote-code-execution" 改为
            "deserialization-gadget-chain"。
        escalate_to
            强制设置 escalation_level（可选）。
            合法值：none | whitebox | manual-review
        append_note
            向 case.notes 追加一条人工备注（可选）。

        返回值
        -------
        dict，包含：
        - applied_changes: 实际执行的修改列表
        - message: 操作摘要
        - case: 修改后的 case 快照
        """
        if not reason or not reason.strip():
            return {
                "error": "override_case 必须提供非空的 reason 参数。",
                "hint": "详述为何需要绕过正常流程，例如：'retry_count 已达 12 次，状态机陷入死循环，需要重置重试计数。'",
            }

        svc = OverrideService(get_default_store())
        try:
            result = svc.override_case(
                case_id=case_id,
                reason=reason,
                force_state=force_state or None,
                reset_retry=reset_retry,
                update_boundary_type=update_boundary_type or None,
                escalate_to=escalate_to or None,
                append_note=append_note or None,
            )
            return result
        except OverrideNotAllowedError as exc:
            return {
                "error": str(exc),
                "case_id": case_id,
            }

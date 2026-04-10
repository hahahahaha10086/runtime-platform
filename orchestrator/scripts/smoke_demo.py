from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .. import config
from ..utils.json_io import load_json_dict, write_json


RUNTIME_ROOT = Path(__file__).resolve().parents[2]
WORKSPACES_ROOT = RUNTIME_ROOT / "workspaces"
TERMINAL_CASE_STATES = {"confirmed", "rejected", "manual-review", "parked"}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="演示 deploy -> blackbox 重试 -> whitebox -> 终态结果 的完整流程"
    )
    parser.add_argument(
        "--case-id",
        default="CASE-SMOKE-0001",
        help="本次 smoke 运行使用的 case 标识",
    )
    parser.add_argument(
        "--keep-workspace",
        action="store_true",
        help="保留已有 workspace，而不是在开始前重置它",
    )
    parser.add_argument(
        "--final-outcome",
        choices=("confirmed", "manual-review", "rejected"),
        default="confirmed",
        help="在 whitebox 轮次中模拟的终态结果",
    )
    args = parser.parse_args()

    workspace = WORKSPACES_ROOT / args.case_id
    if not args.keep_workspace:
        _reset_workspace(workspace)

    print(f"[smoke] 使用 workspace：{workspace}")

    _invoke_orchestrator(args.case_id)
    _write_result_for_current_run(
        workspace,
        status="succeeded",
        summary="部署已完成，环境已准备好进入验证阶段。",
        suggested_next_action="proceed_to_validation",
        evidence_path="evidence/deploy/success.log",
        confidence=0.95,
    )
    _invoke_orchestrator(args.case_id)

    for attempt in range(1, config.BLACKBOX_RETRY_LIMIT + 1):
        run = load_json_dict(workspace / "context" / config.RUN_FILENAME)
        if run.get("task_type") == "whitebox-analysis":
            print("[smoke] 已到达 whitebox 升级阶段")
            break

        _write_result_for_current_run(
            workspace,
            status="inconclusive",
            summary=f"第 {attempt} 次 blackbox 尝试未能确认该 claim。",
            suggested_next_action="retry_with_adjustment",
            evidence_path=f"evidence/validate/attempt-{attempt}.log",
            confidence=0.6,
        )
        _invoke_orchestrator(args.case_id)
    else:
        run = load_json_dict(workspace / "context" / config.RUN_FILENAME)
        print(f"[smoke] 重试后最终任务类型：{run.get('task_type')}")

    _write_whitebox_result_for_current_run(workspace, args.final_outcome)
    _invoke_orchestrator(args.case_id)

    case = load_json_dict(workspace / "context" / config.CASE_FILENAME)
    run = load_json_dict(workspace / "context" / config.RUN_FILENAME)

    print(f"[smoke] case 状态：{case.get('state')}")
    print(f"[smoke] retry 次数：{case.get('retry_count')}")
    print(f"[smoke] escalation 级别：{case.get('escalation_level')}")
    print(f"[smoke] 当前任务：{run.get('task_type')} ({run.get('task_id')})")
    print(f"[smoke] 请求的最终结果：{args.final_outcome}")
    if case.get("state") in TERMINAL_CASE_STATES:
        print("[smoke] 已达到终态；不会再生成下一步指令")
    else:
        instruction = (
            workspace / "instructions" / config.INSTRUCTION_FILENAME
        ).read_text(encoding="utf-8")
        print("[smoke] 下一步指令：")
        print(instruction.rstrip())

    return 0


def _invoke_orchestrator(case_id: str) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(RUNTIME_ROOT)
    subprocess.run(
        [sys.executable, "-m", "orchestrator.main", case_id],
        cwd=RUNTIME_ROOT,
        env=env,
        check=True,
        text=True,
    )


def _write_result_for_current_run(
    workspace: Path,
    *,
    status: str,
    summary: str,
    suggested_next_action: str,
    evidence_path: str,
    confidence: float,
    **kwargs: Any,
) -> None:
    run = load_json_dict(workspace / "context" / config.RUN_FILENAME)
    result_path = workspace / "results" / config.RESULT_FILENAME
    payload: dict[str, Any] = {
        "task_id": run["task_id"],
        "status": status,
        "summary": summary,
        "findings": [
            {
                "type": "observation",
                "key": "signal",
                "value": "observed" if status == "succeeded" else "not_observed",
            }
        ],
        "evidence": [
            {
                "type": "log",
                "path": evidence_path,
                "description": "Smoke demo 产物。",
            }
        ],
        "failure_reason": "" if status == "succeeded" else "Expected validation signal not observed.",
        "suggested_next_action": suggested_next_action,
        "output_files": [evidence_path],
        "confidence": confidence,
    }
    if "deploy_failure_category" in kwargs:
        payload["deploy_failure_category"] = kwargs["deploy_failure_category"]
    if "access_type" in kwargs:
        payload["access_type"] = kwargs["access_type"]
    if "verdict" in kwargs:
        payload["verdict"] = kwargs["verdict"]
    _ensure_artifact(workspace / evidence_path, summary)
    write_json(result_path, payload)


def _write_whitebox_result_for_current_run(workspace: Path, final_outcome: str, **kwargs: Any) -> None:
    run = load_json_dict(workspace / "context" / config.RUN_FILENAME)
    result_path = workspace / "results" / config.RESULT_FILENAME

    if final_outcome == "confirmed":
        status = "succeeded"
        suggested_next_action = "terminate_case"
        failure_reason = ""
        summary = "Whitebox analysis confirmed the claim."
        confidence = 0.98
        evidence_path = "evidence/validate/whitebox-confirmed.log"
        findings = [
            {
                "type": "analysis",
                "key": "verdict",
                "value": "confirmed",
            }
        ]
    elif final_outcome == "manual-review":
        status = "inconclusive"
        suggested_next_action = "request_manual_review"
        failure_reason = "Whitebox analysis 发现了相互冲突的信号，需要人工复核。"
        summary = "Whitebox analysis 未能得出稳定结论。"
        confidence = 0.7
        evidence_path = "evidence/validate/whitebox-manual-review.log"
        findings = [
            {
                "type": "analysis",
                "key": "verdict",
                "value": "manual-review",
            }
        ]
    else:
        status = "failed"
        suggested_next_action = "terminate_case"
        failure_reason = "Whitebox analysis 判断该 claim 不成立。"
        summary = "Whitebox analysis 已拒绝该 claim。"
        confidence = 0.97
        evidence_path = "evidence/validate/whitebox-rejected.log"
        findings = [
            {
                "type": "analysis",
                "key": "verdict",
                "value": "rejected",
            }
        ]

    payload: dict[str, Any] = {
        "task_id": run["task_id"],
        "status": status,
        "summary": summary,
        "findings": findings,
        "evidence": [
            {
                "type": "log",
                "path": evidence_path,
                "description": "Whitebox smoke demo 产物。",
            }
        ],
        "failure_reason": failure_reason,
        "suggested_next_action": suggested_next_action,
        "output_files": [evidence_path],
        "confidence": confidence,
    }
    if "deploy_failure_category" in kwargs:
        payload["deploy_failure_category"] = kwargs["deploy_failure_category"]
    if "access_type" in kwargs:
        payload["access_type"] = kwargs["access_type"]
    if "verdict" in kwargs:
        payload["verdict"] = kwargs["verdict"]
    _ensure_artifact(workspace / evidence_path, summary)
    write_json(result_path, payload)


def _ensure_artifact(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content + "\n", encoding="utf-8")


def _reset_workspace(workspace: Path) -> None:
    if workspace.exists():
        resolved = workspace.resolve()
        if WORKSPACES_ROOT.resolve() not in resolved.parents and resolved != WORKSPACES_ROOT.resolve():
            raise RuntimeError(f"Refusing to remove outside workspace root: {resolved}")
        shutil.rmtree(workspace)


if __name__ == "__main__":
    raise SystemExit(main())

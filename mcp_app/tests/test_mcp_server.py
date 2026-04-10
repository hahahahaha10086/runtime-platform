from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


RUNTIME_ROOT = Path(__file__).resolve().parents[2]
PYTHON_EXE = r"D:\canda\envs\runtime_env\python.exe"


def _case_id(prefix: str) -> str:
    return f"{prefix}-{int(time.time() * 1000)}"


def _tool_text(result) -> str:
    return result.content[0].text


async def _open_session():
    server_params = StdioServerParameters(
        command=PYTHON_EXE,
        args=["-m", "mcp_app.server"],
        cwd=str(RUNTIME_ROOT),
    )
    return stdio_client(server_params)


def test_lists_expected_tools() -> None:
    async def _run() -> None:
        async with await _open_session() as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.list_tools()
                tool_names = {tool.name for tool in result.tools}
                assert "create_case" in tool_names
                assert "advance_case" in tool_names
                assert "submit_deployment_context" in tool_names
                assert "submit_validation_result" in tool_names
                assert "register_artifact" in tool_names

    asyncio.run(_run())


def test_end_to_end_case_flow_reaches_confirmed() -> None:
    async def _run() -> None:
        case_id = _case_id("CASE-MCP-TEST")
        async with await _open_session() as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                created = await session.call_tool(
                    "create_case",
                    {"case_id": case_id, "normalized_claim": "pytest MCP flow"},
                )
                created_payload = json.loads(_tool_text(created))
                assert created_payload["case"]["state"] == "new"

                advanced = await session.call_tool("advance_case", {"case_id": case_id})
                advanced_payload = json.loads(_tool_text(advanced))
                assert advanced_payload["action"] == "issue_instruction"
                deploy_run = advanced_payload["run"]

                deploy_result = await session.call_tool(
                    "submit_deployment_result",
                    {
                        "case_id": case_id,
                        "run_id": deploy_run["run_id"],
                        "result": {
                            "task_id": deploy_run["task_id"],
                            "status": "succeeded",
                            "summary": "deploy ok",
                            "findings": [],
                            "evidence": [],
                            "failure_reason": "",
                            "suggested_next_action": "proceed_to_validation",
                            "output_files": [],
                            "confidence": 0.9,
                        },
                    },
                )
                assert json.loads(_tool_text(deploy_result))["ok"] is True

                context_result = await session.call_tool(
                    "submit_deployment_context",
                    {
                        "case_id": case_id,
                        "run_id": deploy_run["run_id"],
                        "context": {
                            "project_root": created_payload["workspace_root"],
                            "deployment_status": "ready",
                            "base_url": "http://127.0.0.1:18080",
                            "listen_port": 18080,
                            "environment_confirmed": True,
                            "build_status": "success",
                            "run_status": "success",
                            "healthcheck_status": "success",
                            "verification_ready": {"can_verify": True},
                        },
                    },
                )
                assert json.loads(_tool_text(context_result))["ready_for_validation"] is True

                validate_transition = await session.call_tool(
                    "transition_case_if_ready",
                    {"case_id": case_id},
                )
                validate_payload = json.loads(_tool_text(validate_transition))
                assert validate_payload["run"]["phase"] == "validate"
                validate_run = validate_payload["run"]

                validation_result = await session.call_tool(
                    "submit_validation_result",
                    {
                        "case_id": case_id,
                        "run_id": validate_run["run_id"],
                        "result": {
                            "task_id": validate_run["task_id"],
                            "status": "succeeded",
                            "summary": "validation ok",
                            "findings": [],
                            "evidence": [],
                            "failure_reason": "",
                            "verdict": "confirmed",
                            "access_type": "blackbox",
                            "suggested_next_action": "terminate_case",
                            "output_files": [],
                            "confidence": 0.99,
                        },
                    },
                )
                assert json.loads(_tool_text(validation_result))["ok"] is True

                final_transition = await session.call_tool(
                    "transition_case_if_ready",
                    {"case_id": case_id},
                )
                final_payload = json.loads(_tool_text(final_transition))
                assert final_payload["action"] == "terminate"
                assert final_payload["case"]["state"] == "confirmed"
                assert final_payload["case"]["verdict"] == "confirmed"

    asyncio.run(_run())


def test_deployment_context_returns_structured_status_views() -> None:
    async def _run() -> None:
        case_id = _case_id("CASE-MCP-STRUCT")
        async with await _open_session() as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                created = await session.call_tool(
                    "create_case",
                    {"case_id": case_id, "normalized_claim": "structured deployment status"},
                )
                created_payload = json.loads(_tool_text(created))

                advanced = await session.call_tool("advance_case", {"case_id": case_id})
                deploy_run = json.loads(_tool_text(advanced))["run"]

                submitted = await session.call_tool(
                    "submit_deployment_context",
                    {
                        "case_id": case_id,
                        "run_id": deploy_run["run_id"],
                        "context": {
                            "project_root": created_payload["workspace_root"],
                            "deployment_status": "blocked",
                            "environment_confirmed": True,
                            "build_status": "not_run",
                            "run_status": "not_started",
                            "healthcheck_status": "not_started",
                            "failure_category": "target-mismatch",
                            "candidate_targets": [
                                {"path": "E:/project/example-app", "type": "submodule-service"}
                            ],
                            "verification_ready": {"can_verify": False},
                        },
                    },
                )
                submit_payload = json.loads(_tool_text(submitted))
                assert submit_payload["ready_for_validation"] is False
                assert submit_payload["validation_status"]["reason_code"] == "waiting-for-target-selection"
                assert submit_payload["deployment_status_detail"]["suggested_next_action"] == "select_deploy_target"
                assert submit_payload["deployment_status_detail"]["candidate_targets"]

                fetched = await session.call_tool(
                    "get_deployment_context",
                    {"case_id": case_id, "run_id": deploy_run["run_id"]},
                )
                fetched_payload = json.loads(_tool_text(fetched))
                assert fetched_payload["ready_for_validation"] is False
                assert fetched_payload["validation_status"]["reason_code"] == "waiting-for-target-selection"
                assert fetched_payload["deployment_status_detail"]["suggested_next_action"] == "select_deploy_target"
                assert fetched_payload["deployment_status_detail"]["candidate_targets"]

    asyncio.run(_run())

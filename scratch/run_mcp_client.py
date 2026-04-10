import asyncio
import json
import time
from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp.client.session import ClientSession

import os

# Configure the connection to our newly configured environment
server_params = StdioServerParameters(
    command="D:\\canda\\envs\\runtime_env\\python.exe",
    args=["-m", "mcp_app.server"],
    cwd="e:\\project\\vuln-validation-model\\runtime-platform",
    env=dict(os.environ)
)

async def main():
    case_id = f"CASE-MCP-{int(time.time())}"
    print("[*] Starting MCP Client and connecting to runtime-platform MCP server...")
    
    # Establish stdio communication pipeline
    async with stdio_client(server_params) as (read_stream, write_stream):
        # Establish the MCP Session protocol
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            print("[+] Session initialized successfully.\n")
            
            # --- Test 1: Discover Tools ---
            print("[*] Test 1: Listing available tools via MCP:")
            result = await session.list_tools()
            tool_names = [tool.name for tool in result.tools]
            print(f"    Available tools ({len(tool_names)}): {', '.join(tool_names)}\n")

            print(f"[*] Test 2: Creating case '{case_id}'...")
            create_result = await session.call_tool(
                "create_case",
                {
                    "case_id": case_id,
                    "normalized_claim": "Demo MCP orchestration flow",
                }
            )
            print(f"    Raw Response:\n    {create_result.content[0].text}\n")
            created_payload = json.loads(create_result.content[0].text)

            # --- Test 3: Execute a state machine tool ---
            print(f"[*] Test 3: Triggering case orchestration (advance_case) for '{case_id}'...")
            advance_result = await session.call_tool(
                "advance_case",
                {"case_id": case_id}
            )
            print(f"    Raw Response:\n    {advance_result.content[0].text}\n")
            advance_payload = json.loads(advance_result.content[0].text)
            run_id = advance_payload["run"]["run_id"]
            task_id = advance_payload["run"]["task_id"]

            print(f"[*] Test 4: Fetching current run for '{case_id}'...")
            run_result = await session.call_tool(
                "get_current_run",
                {"case_id": case_id},
            )
            print(f"    Raw Response:\n    {run_result.content[0].text}\n")

            print("[*] Test 5: Reading current instruction...")
            instruction_result = await session.call_tool(
                "get_next_instruction",
                {"case_id": case_id},
            )
            print(f"    Raw Response:\n    {instruction_result.content[0].text}\n")

            print("[*] Test 6: Submitting deploy result...")
            deploy_result = await session.call_tool(
                "submit_deployment_result",
                {
                    "case_id": case_id,
                    "run_id": run_id,
                    "result": {
                        "task_id": task_id,
                        "status": "succeeded",
                        "summary": "Deployment succeeded in MCP integration demo",
                        "findings": [],
                        "evidence": [],
                        "failure_reason": "",
                        "suggested_next_action": "proceed_to_validation",
                        "output_files": [],
                        "confidence": 0.95,
                    },
                },
            )
            print(f"    Raw Response:\n    {deploy_result.content[0].text}\n")

            print("[*] Test 7: Submitting deployment context...")
            context_result = await session.call_tool(
                "submit_deployment_context",
                {
                    "case_id": case_id,
                    "run_id": run_id,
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
            print(f"    Raw Response:\n    {context_result.content[0].text}\n")

            print("[*] Test 8: Transitioning case into validation...")
            validate_transition = await session.call_tool(
                "transition_case_if_ready",
                {"case_id": case_id},
            )
            print(f"    Raw Response:\n    {validate_transition.content[0].text}\n")
            validate_payload = json.loads(validate_transition.content[0].text)
            validate_run_id = validate_payload["run"]["run_id"]
            validate_task_id = validate_payload["run"]["task_id"]

            print("[*] Test 9: Submitting validation result...")
            validation_result = await session.call_tool(
                "submit_validation_result",
                {
                    "case_id": case_id,
                    "run_id": validate_run_id,
                    "result": {
                        "task_id": validate_task_id,
                        "status": "succeeded",
                        "summary": "Validation succeeded in MCP integration demo",
                        "findings": [],
                        "evidence": [],
                        "failure_reason": "",
                        "verdict": "confirmed",
                        "access_type": "blackbox",
                        "suggested_next_action": "terminate_case",
                        "output_files": [],
                        "confidence": 0.98,
                    },
                },
            )
            print(f"    Raw Response:\n    {validation_result.content[0].text}\n")

            print("[*] Test 10: Final case transition after validation...")
            final_transition = await session.call_tool(
                "transition_case_if_ready",
                {"case_id": case_id},
            )
            print(f"    Raw Response:\n    {final_transition.content[0].text}\n")

            print("[*] Test 11: Registering an artifact index...")
            artifact_result = await session.call_tool(
                "register_artifact",
                {
                    "case_id": case_id,
                    "run_id": validate_run_id,
                    "artifact_type": "report",
                    "storage_path": created_payload["workspace_root"] + "\\summaries\\report.md",
                    "file_name": "report.md",
                    "description": "Synthetic integration test report",
                },
            )
            print(f"    Raw Response:\n    {artifact_result.content[0].text}\n")

            print("[*] Test 12: Reading final case, context, result, and artifacts...")
            case_result = await session.call_tool("get_case", {"case_id": case_id})
            context_fetch = await session.call_tool(
                "get_deployment_context",
                {"case_id": case_id, "run_id": run_id},
            )
            validation_fetch = await session.call_tool(
                "get_validation_result",
                {"case_id": case_id, "run_id": validate_run_id},
            )
            artifacts_fetch = await session.call_tool(
                "get_case_artifacts",
                {"case_id": case_id},
            )
            print(f"    get_case:\n    {case_result.content[0].text}\n")
            print(f"    get_deployment_context:\n    {context_fetch.content[0].text}\n")
            print(f"    get_validation_result:\n    {validation_fetch.content[0].text}\n")
            print(f"    get_case_artifacts:\n    {artifacts_fetch.content[0].text}\n")
            
            print("[*] All MCP interactions completed successfully!")

if __name__ == "__main__":
    # Windows asyncio policy fix for clean subprocess teardown
    import sys
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    asyncio.run(main())

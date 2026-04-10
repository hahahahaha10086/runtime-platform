from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from mcp_app.middleware import mcp_tool_wrapper

from orchestrator.repositories.run_repo import RunRepository
from orchestrator.services.instruction_writer import write_instruction
from orchestrator.services.orchestrator_service import OrchestratorService
from orchestrator.services.sqlite_store import get_default_store
from orchestrator.services.project_profile_service import ProjectProfileService
from orchestrator.services.workspace import build_workspace_paths, ensure_workspace

def register_orchestrator_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @mcp_tool_wrapper
    def advance_case(case_id: str) -> dict[str, Any]:
        """Advance one orchestration cycle for a case."""
        workspace = ensure_workspace(case_id)
        store = get_default_store()
        service = OrchestratorService(store)
        outcome = service.advance(case_id, workspace)

        if outcome.action == "issue_instruction":
            write_instruction(workspace.instruction_file, outcome.case, outcome.run)

        return {
            "action": outcome.action,
            "message": outcome.message,
            "case": outcome.case.to_dict(),
            "run": outcome.run.to_dict(),
            "instruction_path": str(workspace.instruction_file),
            "instruction_exists": workspace.instruction_file.exists(),
            "result_path": str(workspace.result_file),
            "workspace_root": str(workspace.root),
        }

    @mcp.tool()
    @mcp_tool_wrapper
    def transition_case_if_ready(case_id: str) -> dict[str, Any]:
        """Alias for advancing one orchestration cycle."""
        return advance_case(case_id)

    @mcp.tool()
    @mcp_tool_wrapper
    def get_current_run(case_id: str) -> dict[str, Any]:
        """Return the latest run and instruction metadata for a case."""
        workspace = build_workspace_paths(case_id)
        run = RunRepository(get_default_store()).get_latest_by_case(case_id)

        if run is None:
            return {
                "case_id": case_id,
                "run": None,
                "instruction_path": str(workspace.instruction_file),
                "instruction_exists": workspace.instruction_file.exists(),
                "workspace_root": str(workspace.root),
            }

        return {
            "case_id": case_id,
            "run": run.to_dict(),
            "instruction_path": str(workspace.instruction_file),
            "instruction_exists": workspace.instruction_file.exists(),
            "workspace_root": str(workspace.root),
        }

    @mcp.tool()
    @mcp_tool_wrapper
    def get_next_instruction(case_id: str) -> dict[str, Any]:
        """Return the current instruction file content for a case."""
        workspace = build_workspace_paths(case_id)
        content = ""
        if workspace.instruction_file.exists():
            content = workspace.instruction_file.read_text(encoding="utf-8")
        return {
            "case_id": case_id,
            "instruction_path": str(workspace.instruction_file),
            "instruction_exists": workspace.instruction_file.exists(),
            "content": content,
        }

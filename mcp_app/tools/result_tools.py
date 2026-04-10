from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from mcp_app.middleware import mcp_tool_wrapper
from mcp_app.schemas import ResultInput

from orchestrator.repositories.run_repo import RunRepository
from orchestrator.services.sqlite_store import get_default_store
from orchestrator.services.validation_result_service import (
    ResultNotFoundError,
    ResultOwnershipError,
    ValidationResultService,
)
from orchestrator.services.workspace import build_workspace_paths, ensure_workspace, save_result as save_workspace_result


def register_result_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @mcp_tool_wrapper
    def submit_deployment_result(
        case_id: str,
        run_id: str,
        result: ResultInput,
    ) -> dict[str, Any]:
        """Write a deploy-phase result to the workspace contract file."""
        workspace = ensure_workspace(case_id)
        run = RunRepository(get_default_store()).get_by_run_id(run_id)
        if run is None:
            return {
                "ok": False,
                "error": f"Run '{run_id}' not found",
                "case_id": case_id,
                "run_id": run_id,
            }
        if run.case_id != case_id:
            return {
                "ok": False,
                "error": f"Run '{run_id}' belongs to case '{run.case_id}', not '{case_id}'",
                "case_id": case_id,
                "run_id": run_id,
            }
        if run.phase != "deploy":
            return {
                "ok": False,
                "error": f"Run '{run_id}' is phase '{run.phase}', expected 'deploy'",
                "case_id": case_id,
                "run_id": run_id,
            }

        payload = result.model_dump()
        save_workspace_result(workspace, payload)
        return {
            "ok": True,
            "case_id": case_id,
            "run_id": run_id,
            "result": payload,
            "workspace_path": str(workspace.result_file),
        }

    @mcp.tool()
    @mcp_tool_wrapper
    def submit_validation_result(
        case_id: str,
        run_id: str,
        result: ResultInput,
    ) -> dict[str, Any]:
        """Persist a validation result for a case/run and mirror it to the workspace."""
        workspace = ensure_workspace(case_id)
        service = ValidationResultService(get_default_store())

        try:
            model = service.submit(case_id, run_id, result.model_dump())
        except ResultOwnershipError as exc:
            return {
                "ok": False,
                "error": str(exc),
                "case_id": case_id,
                "run_id": run_id,
            }

        save_workspace_result(workspace, model)
        return {
            "ok": True,
            "case_id": case_id,
            "run_id": run_id,
            "result": model.to_dict(),
            "verdict_summary": service.extract_verdict(case_id, run_id),
            "workspace_path": str(workspace.result_file),
        }

    @mcp.tool()
    @mcp_tool_wrapper
    def get_validation_result(case_id: str, run_id: str = "") -> dict[str, Any]:
        """Fetch the latest validation result for a case."""
        workspace = build_workspace_paths(case_id)
        service = ValidationResultService(get_default_store())
        try:
            model = service.get(case_id, run_id)
        except ResultNotFoundError as exc:
            return {
                "ok": False,
                "error": str(exc),
                "case_id": case_id,
                "run_id": run_id,
                "workspace_path": str(workspace.result_file),
            }

        return {
            "ok": True,
            "case_id": case_id,
            "run_id": run_id,
            "result": model.to_dict(),
            "verdict_summary": service.extract_verdict(case_id, run_id),
            "workspace_path": str(workspace.result_file),
        }

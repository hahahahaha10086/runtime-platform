from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from orchestrator.services.case_service import CaseAlreadyExistsError, CaseService
from orchestrator.services.sqlite_store import get_default_store
from orchestrator.services.workspace import build_workspace_paths, ensure_workspace


def register_case_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def create_case(
        case_id: str,
        normalized_claim: str = "",
        boundary_type: str = "",
        validation_mode: str = "blackbox",
        safety_level: str = "safe-probe",
        source_materials: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create a case workspace and persist the case if it does not exist."""
        workspace = ensure_workspace(case_id)
        service = CaseService(get_default_store())

        try:
            case = service.create(
                case_id,
                normalized_claim=normalized_claim,
                boundary_type=boundary_type,
                validation_mode=validation_mode,
                safety_level=safety_level,
                source_materials=source_materials,
            )
            created = True
        except CaseAlreadyExistsError:
            case = service.get(case_id)
            created = False

        return {
            "created": created,
            "case": case.to_dict(),
            "workspace_root": str(workspace.root),
            "instruction_path": str(workspace.instruction_file),
            "result_path": str(workspace.result_file),
        }

    @mcp.tool()
    def get_case(case_id: str) -> dict[str, Any]:
        """Fetch the latest case state."""
        workspace = build_workspace_paths(case_id)
        case = CaseService(get_default_store()).get(case_id)
        return {
            "case": case.to_dict(),
            "workspace_root": str(workspace.root),
        }

    @mcp.tool()
    def list_cases() -> dict[str, Any]:
        """List all known cases."""
        cases = CaseService(get_default_store()).list_all()
        return {
            "count": len(cases),
            "cases": [case.to_dict() for case in cases],
        }

    @mcp.tool()
    def list_cases_by_state(state: str) -> dict[str, Any]:
        """List cases filtered by state."""
        cases = CaseService(get_default_store()).list_by_state(state)
        return {
            "state": state,
            "count": len(cases),
            "cases": [case.to_dict() for case in cases],
        }

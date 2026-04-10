from __future__ import annotations

from typing import Any
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from orchestrator.services.project_profile_service import ProjectProfileService
from orchestrator.services.sqlite_store import get_default_store


def register_project_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def get_project_profile(project_root: str, project_name: str = "") -> dict[str, Any]:
        """Fetch historical deployment profile and environment snapshot for a project."""
        store = get_default_store()
        service = ProjectProfileService(store)
        project_name = project_name or Path(project_root).name
        
        project = service.get_project_by_root(project_root)
        if not project:
            return {
                "ok": False,
                "error": f"No project found for root {project_root}",
            }
        
        deployment_profile = service.get_deployment_profile(project.project_id)
        probe_snapshot = service.get_latest_probe(project.project_id)
        
        return {
            "ok": True,
            "project_id": project.project_id,
            "project": project.to_dict(),
            "deployment_profile": deployment_profile.to_dict() if deployment_profile else None,
            "latest_probe": probe_snapshot.to_dict() if probe_snapshot else None,
        }

    @mcp.tool()
    def list_projects() -> dict[str, Any]:
        """List all known projects and their profiles."""
        store = get_default_store()
        service = ProjectProfileService(store)
        projects = service.list_projects()
        
        return {
            "ok": True,
            "count": len(projects),
            "projects": [p.to_dict() for p in projects],
        }

import json
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from orchestrator.services.sqlite_store import get_default_store
from orchestrator.services.project_profile_service import ProjectProfileService
from orchestrator.services.workspace import build_workspace_paths

def register_resources(mcp: FastMCP) -> None:
    @mcp.resource("profile://{project_name}")
    def get_project_profile_resource(project_name: str) -> str:
        """Fetch the deployment profile and environment snapshot for a project."""
        store = get_default_store()
        service = ProjectProfileService(store)
        project = service.get_project_by_name(project_name)
        if not project:
            return json.dumps({"error": f"No project found with name {project_name}"})
        
        deployment_profile = service.get_deployment_profile(project.project_id)
        probe_snapshot = service.get_latest_probe(project.project_id)
        
        return json.dumps({
            "project": project.to_dict(),
            "deployment_profile": deployment_profile.to_dict() if deployment_profile else None,
            "latest_probe": probe_snapshot.to_dict() if probe_snapshot else None,
        }, indent=2)

    @mcp.resource("instruction://{case_id}")
    def get_case_instruction_resource(case_id: str) -> str:
        """Read the detailed instruction for a case."""
        workspace = build_workspace_paths(case_id)
        if workspace.instruction_file.exists():
            return workspace.instruction_file.read_text(encoding="utf-8")
        return f"No instruction file generated yet for {case_id}. Has it been advanced?"

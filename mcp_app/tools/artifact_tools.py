from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from orchestrator.services.artifact_service import ArtifactService
from orchestrator.services.sqlite_store import get_default_store


def register_artifact_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def register_artifact(
        case_id: str,
        artifact_type: str,
        storage_path: str,
        file_name: str,
        run_id: str = "",
        storage_type: str = "local_fs",
        mime_type: str = "",
        size_bytes: int | None = None,
        description: str = "",
    ) -> dict[str, Any]:
        """Register an artifact index entry without uploading content."""
        service = ArtifactService(get_default_store())
        artifact_id = service.register(
            case_id=case_id,
            artifact_type=artifact_type,
            storage_path=storage_path,
            file_name=file_name,
            run_id=run_id,
            storage_type=storage_type,
            mime_type=mime_type,
            size_bytes=size_bytes,
            description=description,
        )
        return {
            "ok": True,
            "artifact_id": artifact_id,
            "case_id": case_id,
            "run_id": run_id,
            "storage_path": storage_path,
            "file_name": file_name,
        }

    @mcp.tool()
    def get_case_artifacts(case_id: str, artifact_type: str = "") -> dict[str, Any]:
        """List all registered artifacts for a case."""
        artifacts = ArtifactService(get_default_store()).list_for_case(case_id, artifact_type)
        return {
            "case_id": case_id,
            "artifact_type": artifact_type,
            "count": len(artifacts),
            "artifacts": artifacts,
        }

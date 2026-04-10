from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from mcp_app.middleware import mcp_tool_wrapper
from mcp_app.schemas import DeploymentContextInput

from orchestrator.services.deployment_context_service import (
    ContextNotFoundError,
    DeploymentContextService,
    RunMismatchError,
)
from orchestrator.services.persistence import save_deployment_context
from orchestrator.services.sqlite_store import get_default_store
from orchestrator.services.project_profile_service import ProjectProfileService
from orchestrator.services.workspace import build_workspace_paths, ensure_workspace


def register_context_tools(mcp: FastMCP) -> None:
    def _suggested_next_action(
        model: Any,
        prereqs: dict[str, Any],
    ) -> str:
        explicit = model.verification_ready.get("suggested_next_action", "")
        if explicit:
            return explicit
        if model.failure_category in {"target-mismatch", "needs-harness-selection"}:
            return "select_deploy_target"
        if model.recoverability_status == "stopped-but-recoverable":
            return "recover_deployment"
        if prereqs.get("ready"):
            return "proceed_to_validation"
        return ""

    def _build_context_response(
        case_id: str,
        run_id: str,
        model: Any,
        prereqs: dict[str, Any],
        workspace_path: str,
    ) -> dict[str, Any]:
        suggested_next_action = _suggested_next_action(model, prereqs)
        return {
            "ok": True,
            "case_id": case_id,
            "run_id": run_id,
            "context": model.to_dict(),
            "workspace_path": workspace_path,
            "ready_for_validation": prereqs["ready"],
            "validation_status": {
                "ready": prereqs["ready"],
                "reason_code": prereqs.get("reason_code", ""),
                "reason": prereqs.get("reason", ""),
                "deployment_status": prereqs.get("deployment_status"),
                "recoverability_status": prereqs.get("recoverability_status", "unknown"),
                "environment_confirmed": prereqs.get("environment_confirmed", False),
                "base_url": prereqs.get("base_url"),
                "verification_ready": prereqs.get("verification_ready", {}),
                "failure_category": prereqs.get("failure_category", ""),
            },
            "deployment_status_detail": {
                "deployment_subject_type": model.deployment_subject_type,
                "deploy_target_path": model.deploy_target_path,
                "selected_entrypoint": model.selected_entrypoint,
                "candidate_targets": model.candidate_targets,
                "recoverability_status": model.recoverability_status,
                "failure_category": model.failure_category,
                "suggested_next_action": suggested_next_action,
            },
            "prerequisites": prereqs,
        }

    @mcp.tool()
    @mcp_tool_wrapper
    def run_environment_probes(project_root: str, project_name: str = "") -> dict[str, Any]:
        """Execute environment probes and store the snapshot into the corresponding project profile."""
        import json
        import subprocess
        from pathlib import Path

        store = get_default_store()
        profile_svc = ProjectProfileService(store)
        project_name = project_name or Path(project_root).name
        
        project, _ = profile_svc.ensure_project(project_root, project_name)

        gate_status = profile_svc.probe_gate_status(project.project_id)
        if not gate_status["probe_required"]:
            return {
                "ok": True,
                "cached": True,
                "project_id": project.project_id,
                "probe_result": gate_status["latest_probe"],
            }

        probe_script_path = Path(__file__).parent.parent.parent / "tools" / "env-probe" / "scripts" / "run-probes.ps1"
        cmd = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(probe_script_path),
            "-WorkspacePath", project_root
        ]

        try:
            result = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
                timeout=90,
            )
            output_json = result.stdout.strip()
            probe_result = json.loads(output_json) if output_json else {}
            
            snapshot = profile_svc.record_probe(
                project.project_id,
                probe_result,
                environment_summary="Auto-probed via MCP",
            )
            return {
                "ok": True,
                "cached": False,
                "project_id": project.project_id,
                "probe_result": snapshot.to_dict(),
            }
        except subprocess.CalledProcessError as e:
            return {
                "ok": False,
                "error": f"Probe execution failed: {e.stderr}",
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "error": "Probe execution timed out after 90 seconds",
            }
        except json.JSONDecodeError as e:
            return {
                "ok": False,
                "error": f"Failed to parse probe output: {e}",
            }

    @mcp.tool()
    @mcp_tool_wrapper
    def submit_deployment_context(
        case_id: str,
        run_id: str,
        context: DeploymentContextInput,
    ) -> dict[str, Any]:
        """Persist deployment context for a case/run and mirror it to the workspace."""
        workspace = ensure_workspace(case_id)
        service = DeploymentContextService(get_default_store())

        try:
            model = service.submit(case_id, run_id, context.model_dump())
        except RunMismatchError as exc:
            return {
                "ok": False,
                "error": str(exc),
                "case_id": case_id,
                "run_id": run_id,
            }

        save_deployment_context(workspace.deployment_context_file, model)
        prereqs = service.validation_prerequisites(case_id, run_id)
        suggested_next_action = _suggested_next_action(model, prereqs)
        return _build_context_response(
            case_id, run_id, model, prereqs, str(workspace.deployment_context_file)
        )

    @mcp.tool()
    @mcp_tool_wrapper
    def get_deployment_context(case_id: str, run_id: str = "") -> dict[str, Any]:
        """Fetch deployment context, optionally using the latest context for the case."""
        workspace = build_workspace_paths(case_id)
        service = DeploymentContextService(get_default_store())
        try:
            model = service.get(case_id, run_id)
        except ContextNotFoundError as exc:
            return {
                "ok": False,
                "error": str(exc),
                "case_id": case_id,
                "run_id": run_id,
                "workspace_path": str(workspace.deployment_context_file),
            }

        prereqs = service.validation_prerequisites(case_id, run_id)
        suggested_next_action = _suggested_next_action(model, prereqs)
        return _build_context_response(
            case_id, run_id, model, prereqs, str(workspace.deployment_context_file)
        )

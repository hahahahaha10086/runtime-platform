"""ProjectProfileService — manages project-level long-lived memory.

This service is the single point of access for reading and writing the three
project-level tables introduced in Phase 3:

  projects                      — identity record, one row per project root
  project_environment_snapshots — append-only env-probe history
  project_deployment_profiles   — mutable "learned facts" about how to deploy

Callers should use this service instead of touching the three repos directly.
"""
from __future__ import annotations

from typing import Any

from ..models.project_profile import (
    ProjectDeploymentProfile,
    ProjectEnvironmentSnapshot,
    ProjectModel,
)
from ..repositories.project_repo import ProjectRepository
from ..services.sqlite_store import SQLiteRuntimeStore
from ..utils.timestamps import now_iso


class ProjectProfileService:
    def __init__(self, store: SQLiteRuntimeStore) -> None:
        self._repo = ProjectRepository(store)

    # ------------------------------------------------------------------ project identity

    def ensure_project(
        self,
        project_root: str,
        project_name: str,
        *,
        language: str = "",
        build_system: str = "",
        artifact_kind: str = "",
        project_role: str = "",
    ) -> tuple[ProjectModel, bool]:
        """Return the project record, creating it if it doesn't exist yet.

        Returns (project, created).  Use *created* to decide whether to kick
        off an initial env-probe.
        """
        return self._repo.get_or_create(
            project_root,
            project_name,
            language=language,
            build_system=build_system,
            artifact_kind=artifact_kind,
            project_role=project_role,
        )

    def get_project_by_root(self, project_root: str) -> ProjectModel | None:
        return self._repo.get_by_root(project_root)

    def get_project_by_id(self, project_id: str) -> ProjectModel | None:
        return self._repo.get_by_id(project_id)

    def list_projects(self) -> list[ProjectModel]:
        return self._repo.list_projects()

    # ------------------------------------------------------------------ environment probes

    def record_probe(
        self,
        project_id: str,
        probe_result: dict[str, Any],
        *,
        probe_confidence: str = "",
        environment_summary: str = "",
    ) -> ProjectEnvironmentSnapshot:
        """Append a new env-probe snapshot for a project.

        Each call creates a new row — history is kept forever.
        """
        snapshot = ProjectEnvironmentSnapshot.new(
            project_id,
            probe_result,
            probe_time=now_iso(),
            probe_confidence=probe_confidence,
            environment_summary=environment_summary,
        )
        self._repo.add_environment_snapshot(snapshot)
        return snapshot

    def get_latest_probe(self, project_id: str) -> ProjectEnvironmentSnapshot | None:
        """Return the most recent env probe, or None if the project has never been probed."""
        return self._repo.get_latest_snapshot(project_id)

    def has_valid_probe(self, project_id: str, *, max_age_hours: float = 24.0) -> bool:
        """Return True if the project has a probe taken within *max_age_hours*.

        This is the check that the deployment gate uses to decide whether an
        env-probe can be skipped.
        """
        snapshot = self.get_latest_probe(project_id)
        if snapshot is None:
            return False
        if not snapshot.probe_time:
            return False
        try:
            from datetime import datetime, timezone
            probe_dt = datetime.fromisoformat(snapshot.probe_time.replace("Z", "+00:00"))
            now_dt = datetime.now(timezone.utc)
            age_hours = (now_dt - probe_dt).total_seconds() / 3600
            return age_hours <= max_age_hours
        except (ValueError, TypeError):
            return False

    # ------------------------------------------------------------------ deployment facts

    def get_deployment_profile(self, project_id: str) -> ProjectDeploymentProfile | None:
        return self._repo.get_deployment_profile(project_id)

    def record_successful_deploy(
        self,
        project_id: str,
        *,
        entrypoint: str = "",
        artifact: str = "",
        port: int | None = None,
        base_url: str = "",
        preferred_deploy_target: str = "",
    ) -> ProjectDeploymentProfile:
        """Update the deployment profile after a confirmed successful deploy."""
        return self._repo.patch_deployment_profile(
            project_id,
            preferred_deploy_target=preferred_deploy_target or None,
            add_entrypoint=entrypoint or None,
            add_artifact=artifact or None,
            add_port=port,
            add_base_url=base_url or None,
            last_success_deploy_time=now_iso(),
            is_recoverable=True,
        )

    def record_successful_build(self, project_id: str, *, artifact: str = "") -> ProjectDeploymentProfile:
        return self._repo.patch_deployment_profile(
            project_id,
            add_artifact=artifact or None,
            last_success_build_time=now_iso(),
        )

    def record_successful_validation(self, project_id: str) -> ProjectDeploymentProfile:
        return self._repo.patch_deployment_profile(
            project_id,
            last_success_validate_time=now_iso(),
        )

    def record_failure(self, project_id: str, reason: str) -> ProjectDeploymentProfile:
        return self._repo.patch_deployment_profile(
            project_id,
            recent_failure_reason=reason,
            is_recoverable=False,
        )

    def mark_recoverable(self, project_id: str, *, is_recoverable: bool = True) -> ProjectDeploymentProfile:
        return self._repo.patch_deployment_profile(project_id, is_recoverable=is_recoverable)

    # ------------------------------------------------------------------ probe gate helper

    def probe_gate_status(self, project_id: str) -> dict[str, Any]:
        """Return a structured report on whether env-probe can be skipped.

        This is the data the deployment gate decision reads to decide if it
        must block and run env-probe first.

        Return shape:
          probe_required  bool
          reason          str
          latest_probe    dict | None
        """
        snapshot = self.get_latest_probe(project_id)
        if snapshot is None:
            return {
                "probe_required": True,
                "reason": "no-prior-probe",
                "latest_probe": None,
            }

        if self.has_valid_probe(project_id):
            return {
                "probe_required": False,
                "reason": "probe-fresh",
                "latest_probe": snapshot.to_dict(),
            }

        return {
            "probe_required": True,
            "reason": "probe-expired",
            "latest_probe": snapshot.to_dict(),
        }

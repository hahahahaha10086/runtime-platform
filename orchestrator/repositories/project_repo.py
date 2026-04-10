"""Repository for the three project-level persistent tables.

Tables managed here:
  projects
  project_environment_snapshots
  project_deployment_profiles
"""
from __future__ import annotations

import json
import uuid
from typing import TYPE_CHECKING, Any

from ..models.project_profile import (
    ProjectDeploymentProfile,
    ProjectEnvironmentSnapshot,
    ProjectModel,
)
from ..utils.timestamps import now_iso

if TYPE_CHECKING:
    from ..services.sqlite_store import SQLiteRuntimeStore


def _jdumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class ProjectRepository:
    """CRUD access for projects, environment snapshots and deployment profiles."""

    def __init__(self, store: "SQLiteRuntimeStore") -> None:
        self._store = store

    # ------------------------------------------------------------------ projects

    def get_by_root(self, project_root: str) -> ProjectModel | None:
        """Look up a project by its canonical on-disk root path."""
        row = self._store._conn.execute(
            "SELECT * FROM projects WHERE project_root = ?",
            (project_root,),
        ).fetchone()
        return ProjectModel.from_dict(dict(row)) if row else None

    def get_by_id(self, project_id: str) -> ProjectModel | None:
        row = self._store._conn.execute(
            "SELECT * FROM projects WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        return ProjectModel.from_dict(dict(row)) if row else None

    def list_projects(self) -> list[ProjectModel]:
        rows = self._store._conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [ProjectModel.from_dict(dict(r)) for r in rows]

    def upsert_project(self, project: ProjectModel) -> None:
        now = now_iso()
        self._store._conn.execute(
            """
            INSERT INTO projects (
                project_id, project_root, project_name, language,
                build_system, artifact_kind, project_role, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
                project_root=excluded.project_root,
                project_name=excluded.project_name,
                language=excluded.language,
                build_system=excluded.build_system,
                artifact_kind=excluded.artifact_kind,
                project_role=excluded.project_role,
                updated_at=?
            """,
            (
                project.project_id,
                project.project_root,
                project.project_name,
                project.language,
                project.build_system,
                project.artifact_kind,
                project.project_role,
                project.created_at or now,
                now,
                now,  # for the DO UPDATE updated_at
            ),
        )
        self._store._conn.commit()

    def get_or_create(
        self,
        project_root: str,
        project_name: str,
        *,
        language: str = "",
        build_system: str = "",
        artifact_kind: str = "",
        project_role: str = "",
    ) -> tuple[ProjectModel, bool]:
        """Return (project, created).  Creates the record if it doesn't exist."""
        existing = self.get_by_root(project_root)
        if existing is not None:
            return existing, False
        now = now_iso()
        project = ProjectModel.new(
            project_root,
            project_name,
            language=language,
            build_system=build_system,
            artifact_kind=artifact_kind,
            project_role=project_role,
            now=now,
        )
        self.upsert_project(project)
        return project, True

    # ------------------------------------------------------------------ env snapshots

    def add_environment_snapshot(self, snapshot: ProjectEnvironmentSnapshot) -> None:
        """Append a new probe snapshot (never updates; history is kept forever)."""
        self._store._conn.execute(
            """
            INSERT INTO project_environment_snapshots (
                id, project_id, probe_result_json, probe_time,
                probe_confidence, environment_summary
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                snapshot.id or str(uuid.uuid4()),
                snapshot.project_id,
                _jdumps(snapshot.probe_result),
                snapshot.probe_time,
                snapshot.probe_confidence,
                snapshot.environment_summary,
            ),
        )
        self._store._conn.commit()

    def get_latest_snapshot(self, project_id: str) -> ProjectEnvironmentSnapshot | None:
        """Return the most recent env probe for this project."""
        row = self._store._conn.execute(
            """
            SELECT * FROM project_environment_snapshots
            WHERE project_id = ?
            ORDER BY probe_time DESC, rowid DESC
            LIMIT 1
            """,
            (project_id,),
        ).fetchone()
        return ProjectEnvironmentSnapshot.from_dict(dict(row)) if row else None

    def list_snapshots(self, project_id: str, limit: int = 10) -> list[ProjectEnvironmentSnapshot]:
        rows = self._store._conn.execute(
            """
            SELECT * FROM project_environment_snapshots
            WHERE project_id = ?
            ORDER BY probe_time DESC, rowid DESC
            LIMIT ?
            """,
            (project_id, limit),
        ).fetchall()
        return [ProjectEnvironmentSnapshot.from_dict(dict(r)) for r in rows]

    # ------------------------------------------------------------------ deployment profile

    def get_deployment_profile(self, project_id: str) -> ProjectDeploymentProfile | None:
        row = self._store._conn.execute(
            "SELECT * FROM project_deployment_profiles WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        return ProjectDeploymentProfile.from_dict(dict(row)) if row else None

    def upsert_deployment_profile(self, profile: ProjectDeploymentProfile) -> None:
        now = now_iso()
        self._store._conn.execute(
            """
            INSERT INTO project_deployment_profiles (
                id, project_id, deploy_target_candidates_json, preferred_deploy_target,
                known_entrypoints_json, known_artifacts_json, known_ports_json,
                known_base_urls_json, last_success_build_time, last_success_deploy_time,
                last_success_validate_time, recent_failure_reason, is_recoverable, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
                deploy_target_candidates_json=excluded.deploy_target_candidates_json,
                preferred_deploy_target=excluded.preferred_deploy_target,
                known_entrypoints_json=excluded.known_entrypoints_json,
                known_artifacts_json=excluded.known_artifacts_json,
                known_ports_json=excluded.known_ports_json,
                known_base_urls_json=excluded.known_base_urls_json,
                last_success_build_time=excluded.last_success_build_time,
                last_success_deploy_time=excluded.last_success_deploy_time,
                last_success_validate_time=excluded.last_success_validate_time,
                recent_failure_reason=excluded.recent_failure_reason,
                is_recoverable=excluded.is_recoverable,
                updated_at=excluded.updated_at
            """,
            (
                profile.id or str(uuid.uuid4()),
                profile.project_id,
                _jdumps(profile.deploy_target_candidates),
                profile.preferred_deploy_target,
                _jdumps(profile.known_entrypoints),
                _jdumps(profile.known_artifacts),
                _jdumps(profile.known_ports),
                _jdumps(profile.known_base_urls),
                profile.last_success_build_time,
                profile.last_success_deploy_time,
                profile.last_success_validate_time,
                profile.recent_failure_reason,
                int(profile.is_recoverable),
                now,
            ),
        )
        self._store._conn.commit()

    def patch_deployment_profile(
        self,
        project_id: str,
        *,
        preferred_deploy_target: str | None = None,
        add_entrypoint: str | None = None,
        add_artifact: str | None = None,
        add_port: int | None = None,
        add_base_url: str | None = None,
        last_success_build_time: str | None = None,
        last_success_deploy_time: str | None = None,
        last_success_validate_time: str | None = None,
        recent_failure_reason: str | None = None,
        is_recoverable: bool | None = None,
    ) -> ProjectDeploymentProfile:
        """Fetch, patch, and save the deployment profile.  Creates a blank one if absent."""
        profile = self.get_deployment_profile(project_id)
        if profile is None:
            profile = ProjectDeploymentProfile.new(project_id, now=now_iso())

        if preferred_deploy_target is not None:
            profile = _replace(profile, preferred_deploy_target=preferred_deploy_target)
        if add_entrypoint and add_entrypoint not in profile.known_entrypoints:
            profile = _replace(profile, known_entrypoints=[*profile.known_entrypoints, add_entrypoint])
        if add_artifact and add_artifact not in profile.known_artifacts:
            profile = _replace(profile, known_artifacts=[*profile.known_artifacts, add_artifact])
        if add_port is not None and add_port not in profile.known_ports:
            profile = _replace(profile, known_ports=[*profile.known_ports, add_port])
        if add_base_url and add_base_url not in profile.known_base_urls:
            profile = _replace(profile, known_base_urls=[*profile.known_base_urls, add_base_url])
        if last_success_build_time is not None:
            profile = _replace(profile, last_success_build_time=last_success_build_time)
        if last_success_deploy_time is not None:
            profile = _replace(profile, last_success_deploy_time=last_success_deploy_time)
        if last_success_validate_time is not None:
            profile = _replace(profile, last_success_validate_time=last_success_validate_time)
        if recent_failure_reason is not None:
            profile = _replace(profile, recent_failure_reason=recent_failure_reason)
        if is_recoverable is not None:
            profile = _replace(profile, is_recoverable=is_recoverable)

        self.upsert_deployment_profile(profile)
        return profile


def _replace(obj: Any, **kwargs: Any) -> Any:
    """dataclass-friendly field replacement without requiring dataclasses.replace."""
    import dataclasses
    return dataclasses.replace(obj, **kwargs)

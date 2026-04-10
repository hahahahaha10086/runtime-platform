"""Domain models for project-level persistent profiles.

These models carry long-lived facts about a project that survive across
multiple cases and runs.  They are the project-level memory the system
was previously missing.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ProjectModel:
    """Immutable identity record for a project."""

    project_id: str
    project_root: str
    project_name: str
    language: str = ""
    build_system: str = ""
    artifact_kind: str = ""
    project_role: str = ""
    created_at: str = ""
    updated_at: str = ""

    @classmethod
    def new(
        cls,
        project_root: str,
        project_name: str,
        *,
        language: str = "",
        build_system: str = "",
        artifact_kind: str = "",
        project_role: str = "",
        now: str = "",
    ) -> "ProjectModel":
        return cls(
            project_id=str(uuid.uuid4()),
            project_root=project_root,
            project_name=project_name,
            language=language,
            build_system=build_system,
            artifact_kind=artifact_kind,
            project_role=project_role,
            created_at=now,
            updated_at=now,
        )

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ProjectModel":
        return cls(
            project_id=d["project_id"],
            project_root=d.get("project_root", ""),
            project_name=d.get("project_name", ""),
            language=d.get("language", ""),
            build_system=d.get("build_system", ""),
            artifact_kind=d.get("artifact_kind", ""),
            project_role=d.get("project_role", ""),
            created_at=d.get("created_at", ""),
            updated_at=d.get("updated_at", ""),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "project_root": self.project_root,
            "project_name": self.project_name,
            "language": self.language,
            "build_system": self.build_system,
            "artifact_kind": self.artifact_kind,
            "project_role": self.project_role,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(slots=True)
class ProjectEnvironmentSnapshot:
    """A single point-in-time env-probe result attached to a project.

    Multiple snapshots may exist per project, ordered by probe_time desc.
    The latest one is considered the current environment profile.
    """

    id: str
    project_id: str
    probe_result: dict[str, Any] = field(default_factory=dict)
    probe_time: str = ""
    probe_confidence: str = ""
    environment_summary: str = ""

    @classmethod
    def new(
        cls,
        project_id: str,
        probe_result: dict[str, Any],
        *,
        probe_time: str = "",
        probe_confidence: str = "",
        environment_summary: str = "",
    ) -> "ProjectEnvironmentSnapshot":
        return cls(
            id=str(uuid.uuid4()),
            project_id=project_id,
            probe_result=probe_result,
            probe_time=probe_time,
            probe_confidence=probe_confidence,
            environment_summary=environment_summary,
        )

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ProjectEnvironmentSnapshot":
        import json

        raw = d.get("probe_result_json") or d.get("probe_result")
        if isinstance(raw, str):
            try:
                probe_result = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                probe_result = {}
        elif isinstance(raw, dict):
            probe_result = raw
        else:
            probe_result = {}

        return cls(
            id=d["id"],
            project_id=d["project_id"],
            probe_result=probe_result,
            probe_time=d.get("probe_time", ""),
            probe_confidence=d.get("probe_confidence", ""),
            environment_summary=d.get("environment_summary", ""),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "probe_result": self.probe_result,
            "probe_time": self.probe_time,
            "probe_confidence": self.probe_confidence,
            "environment_summary": self.environment_summary,
        }

    def java_env(self) -> dict[str, Any]:
        """Convenience accessor for java_env sub-section in the probe result."""
        return self.probe_result.get("java_env", {})

    def is_java_buildable(self) -> bool:
        """True if we have enough evidence that Java builds can succeed."""
        je = self.java_env()
        return bool(je.get("java_on_path") or je.get("java_home_valid"))


@dataclass(slots=True)
class ProjectDeploymentProfile:
    """Accumulated deployment knowledge for a project across all cases.

    This is the long-term memory that lets the system avoid re-discovering
    facts (entrypoints, artifacts, ports) it learned in a previous case.
    """

    id: str
    project_id: str
    deploy_target_candidates: list[str] = field(default_factory=list)
    preferred_deploy_target: str = ""
    known_entrypoints: list[str] = field(default_factory=list)
    known_artifacts: list[str] = field(default_factory=list)
    known_ports: list[int] = field(default_factory=list)
    known_base_urls: list[str] = field(default_factory=list)
    last_success_build_time: str = ""
    last_success_deploy_time: str = ""
    last_success_validate_time: str = ""
    recent_failure_reason: str = ""
    is_recoverable: bool = False
    updated_at: str = ""

    @classmethod
    def new(cls, project_id: str, *, now: str = "") -> "ProjectDeploymentProfile":
        return cls(
            id=str(uuid.uuid4()),
            project_id=project_id,
            updated_at=now,
        )

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ProjectDeploymentProfile":
        import json

        def _jlist(key: str) -> list:
            raw = d.get(key)
            if raw is None:
                return []
            if isinstance(raw, str):
                try:
                    return json.loads(raw)
                except (json.JSONDecodeError, TypeError):
                    return []
            return list(raw)

        return cls(
            id=d["id"],
            project_id=d["project_id"],
            deploy_target_candidates=_jlist("deploy_target_candidates_json") or _jlist("deploy_target_candidates"),
            preferred_deploy_target=d.get("preferred_deploy_target", ""),
            known_entrypoints=_jlist("known_entrypoints_json") or _jlist("known_entrypoints"),
            known_artifacts=_jlist("known_artifacts_json") or _jlist("known_artifacts"),
            known_ports=_jlist("known_ports_json") or _jlist("known_ports"),
            known_base_urls=_jlist("known_base_urls_json") or _jlist("known_base_urls"),
            last_success_build_time=d.get("last_success_build_time", ""),
            last_success_deploy_time=d.get("last_success_deploy_time", ""),
            last_success_validate_time=d.get("last_success_validate_time", ""),
            recent_failure_reason=d.get("recent_failure_reason", ""),
            is_recoverable=bool(d.get("is_recoverable", False)),
            updated_at=d.get("updated_at", ""),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "deploy_target_candidates": self.deploy_target_candidates,
            "preferred_deploy_target": self.preferred_deploy_target,
            "known_entrypoints": self.known_entrypoints,
            "known_artifacts": self.known_artifacts,
            "known_ports": self.known_ports,
            "known_base_urls": self.known_base_urls,
            "last_success_build_time": self.last_success_build_time,
            "last_success_deploy_time": self.last_success_deploy_time,
            "last_success_validate_time": self.last_success_validate_time,
            "recent_failure_reason": self.recent_failure_reason,
            "is_recoverable": self.is_recoverable,
            "updated_at": self.updated_at,
        }

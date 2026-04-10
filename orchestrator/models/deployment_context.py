from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _as_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, Mapping):
        return dict(value)
    return {}


def _as_int(value: Any, default: int | None = None) -> int | None:
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    return bool(value)


def _is_library_deployment(deployment_status: str) -> bool:
    """Library/whitebox projects have no running service process."""
    return deployment_status in {"library-ready", "whitebox-ready"}


def _merge_verification_ready(
    verification_ready: Mapping[str, Any] | None,
    *,
    environment_confirmed: bool,
    requires_manual_review: bool,
    build_status: str,
    run_status: str,
    healthcheck_status: str,
    deployment_status: str,
    raw_evidence_locations: list[str],
) -> dict[str, Any]:
    ready = dict(verification_ready or {})
    if "can_verify" not in ready:
        if _is_library_deployment(deployment_status):
            # Library projects have no running process — only build success required.
            ready["can_verify"] = (
                environment_confirmed
                and not requires_manual_review
                and build_status == "success"
            )
        else:
            ready["can_verify"] = (
                environment_confirmed
                and not requires_manual_review
                and build_status == "success"
                and run_status == "success"
                and healthcheck_status in {"success", "passed"}
            )
    # Library projects are not network-reachable by definition.
    if _is_library_deployment(deployment_status):
        ready.setdefault("reachable", False)
        ready.setdefault("preferred_validation_mode", "whitebox")
    else:
        ready.setdefault("reachable", healthcheck_status in {"success", "passed"})
        ready.setdefault("preferred_validation_mode", "blackbox")
    ready.setdefault("requires_manual_review", requires_manual_review)
    ready.setdefault("reason", "")
    ready.setdefault("evidence", list(raw_evidence_locations))
    ready.setdefault("deployment_status", deployment_status)
    return ready


def _derive_deployment_status(
    value: Any,
    *,
    environment_confirmed: bool,
    requires_manual_review: bool,
    build_status: str,
    run_status: str,
    healthcheck_status: str,
    verification_ready: Mapping[str, Any] | None,
    project_classification: Mapping[str, Any] | None = None,
) -> str:
    if isinstance(value, str) and value:
        return value

    if verification_ready and "deployment_status" in verification_ready:
        candidate = str(verification_ready.get("deployment_status", "")).strip()
        if candidate:
            return candidate

    if requires_manual_review:
        return "manual-review"

    if environment_confirmed and build_status == "success" and run_status == "success":
        if healthcheck_status in {"success", "passed"}:
            return "ready"
        return "deployed"

    # Library/whitebox: build-only success path (no running process expected).
    # Two signals are accepted:
    # 1. Explicit: run_status in ("", not_started, not_applicable)
    # 2. Implicit: project_classification.project_role = library | toolchain
    _project_role = str((project_classification or {}).get("project_role", ""))
    _is_library_project = _project_role in {"library", "toolchain"}
    if environment_confirmed and build_status == "success" and (
        run_status in {"", "not_started", "not_applicable"}
        or _is_library_project
    ):
        return "library-ready"

    if build_status in {"failed", "error"} or run_status in {"failed", "error"}:
        return "blocked"

    return "collecting"


@dataclass(slots=True)
class DeploymentContextModel:
    context_version: int = 2
    project_root: str = ""
    target_project_name: str = ""
    target_environment: str = ""
    runtime_stack: dict[str, Any] = field(default_factory=dict)
    deployment_status: str = "not_started"
    deployment_strategy: str = ""
    selected_entrypoint: str = ""
    entrypoint_candidates: list[str] = field(default_factory=list)
    executed_entrypoint: str = ""
    listen_host: str = "127.0.0.1"
    listen_port: int | None = None
    base_url: str = ""
    pid: int | None = None
    process_name: str = ""
    dependencies: dict[str, Any] = field(default_factory=dict)
    auth: dict[str, Any] = field(default_factory=dict)
    verification_ready: dict[str, Any] = field(default_factory=dict)
    blocked_actions: list[str] = field(default_factory=list)
    requires_manual_review: bool = False
    environment_confirmed: bool = False
    environment_compatibility: str = "unknown"
    build_status: str = "not_started"
    run_status: str = "not_started"
    healthcheck_status: str = "not_started"
    raw_evidence_locations: list[str] = field(default_factory=list)
    risk_notes: list[str] = field(default_factory=list)
    failure_category: str = ""
    wrong_assumption: str = ""
    correction_action: str = ""
    should_retry: bool = False
    deployment_subject_type: str = ""
    deploy_target_path: str = ""
    target_scope: str = ""
    candidate_targets: list[dict[str, Any]] = field(default_factory=list)
    recoverability_status: str = "unknown"
    historical_evidence: dict[str, Any] = field(default_factory=dict)
    project_classification: dict[str, Any] = field(default_factory=dict)
    subject_selection_reason: str = ""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "DeploymentContextModel":
        environment_confirmed = _as_bool(data.get("environment_confirmed", False))
        requires_manual_review = _as_bool(data.get("requires_manual_review", False))
        build_status = str(data.get("build_status", "not_started"))
        run_status = str(data.get("run_status", "not_started"))
        healthcheck_status = str(data.get("healthcheck_status", "not_started"))
        raw_evidence_locations = _as_list(data.get("raw_evidence_locations"))
        verification_ready = _as_dict(data.get("verification_ready"))
        # R-5: parse project_classification early so _derive_deployment_status
        # can detect library/toolchain projects via project_role.
        project_classification = _as_dict(data.get("project_classification"))
        deployment_status = _derive_deployment_status(
            data.get("deployment_status"),
            environment_confirmed=environment_confirmed,
            requires_manual_review=requires_manual_review,
            build_status=build_status,
            run_status=run_status,
            healthcheck_status=healthcheck_status,
            verification_ready=verification_ready,
            project_classification=project_classification,
        )

        merged_verification_ready = _merge_verification_ready(
            verification_ready,
            environment_confirmed=environment_confirmed,
            requires_manual_review=requires_manual_review,
            build_status=build_status,
            run_status=run_status,
            healthcheck_status=healthcheck_status,
            deployment_status=deployment_status,
            raw_evidence_locations=raw_evidence_locations,
        )

        context_version = _as_int(data.get("context_version"))
        if context_version is None:
            context_version = 2 if any(
                key in data
                for key in (
                    "context_version",
                    "project_root",
                    "runtime_stack",
                    "deployment_status",
                    "verification_ready",
                    "deployment_strategy",
                    "listen_host",
                    "listen_port",
                    "base_url",
                    "dependencies",
                    "auth",
                    "risk_notes",
                )
            ) else 1

        return cls(
            context_version=context_version,
            project_root=str(data.get("project_root", "")),
            target_project_name=str(data.get("target_project_name", "")),
            target_environment=str(data.get("target_environment", "")),
            runtime_stack=_as_dict(data.get("runtime_stack")),
            deployment_status=deployment_status,
            deployment_strategy=str(data.get("deployment_strategy", "")),
            selected_entrypoint=str(data.get("selected_entrypoint", "")),
            entrypoint_candidates=_as_list(data.get("entrypoint_candidates")),
            executed_entrypoint=str(data.get("executed_entrypoint", "")),
            listen_host=str(data.get("listen_host", "127.0.0.1")),
            listen_port=_as_int(data.get("listen_port")),
            base_url=str(data.get("base_url", "")),
            pid=_as_int(data.get("pid")),
            process_name=str(data.get("process_name", "")),
            dependencies=_as_dict(data.get("dependencies")),
            auth=_as_dict(data.get("auth")),
            verification_ready=merged_verification_ready,
            blocked_actions=_as_list(data.get("blocked_actions")),
            requires_manual_review=requires_manual_review,
            environment_confirmed=environment_confirmed,
            environment_compatibility=str(
                data.get("environment_compatibility", "unknown")
            ),
            build_status=build_status,
            run_status=run_status,
            healthcheck_status=healthcheck_status,
            raw_evidence_locations=raw_evidence_locations,
            risk_notes=_as_list(data.get("risk_notes")),
            failure_category=str(data.get("failure_category", "")),
            wrong_assumption=str(data.get("wrong_assumption", "")),
            correction_action=str(data.get("correction_action", "")),
            should_retry=_as_bool(data.get("should_retry", False)),
            deployment_subject_type=str(data.get("deployment_subject_type", "")),
            deploy_target_path=str(data.get("deploy_target_path", "")),
            target_scope=str(data.get("target_scope", "")),
            candidate_targets=[_as_dict(c) for c in data.get("candidate_targets", [])] if isinstance(data.get("candidate_targets"), list) else [],
            recoverability_status=str(data.get("recoverability_status", "unknown")),
            historical_evidence=_as_dict(data.get("historical_evidence")),
            project_classification=project_classification,
            subject_selection_reason=str(data.get("subject_selection_reason", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "context_version": self.context_version,
            "project_root": self.project_root,
            "target_project_name": self.target_project_name,
            "target_environment": self.target_environment,
            "runtime_stack": dict(self.runtime_stack),
            "deployment_status": self.deployment_status,
            "deployment_strategy": self.deployment_strategy,
            "selected_entrypoint": self.selected_entrypoint,
            "entrypoint_candidates": list(self.entrypoint_candidates),
            "executed_entrypoint": self.executed_entrypoint,
            "listen_host": self.listen_host,
            "listen_port": self.listen_port,
            "base_url": self.base_url,
            "pid": self.pid,
            "process_name": self.process_name,
            "dependencies": dict(self.dependencies),
            "auth": dict(self.auth),
            "verification_ready": dict(self.verification_ready),
            "blocked_actions": list(self.blocked_actions),
            "requires_manual_review": self.requires_manual_review,
            "environment_confirmed": self.environment_confirmed,
            "environment_compatibility": self.environment_compatibility,
            "build_status": self.build_status,
            "run_status": self.run_status,
            "healthcheck_status": self.healthcheck_status,
            "raw_evidence_locations": list(self.raw_evidence_locations),
            "risk_notes": list(self.risk_notes),
            "failure_category": self.failure_category,
            "wrong_assumption": self.wrong_assumption,
            "correction_action": self.correction_action,
            "should_retry": self.should_retry,
            "deployment_subject_type": self.deployment_subject_type,
            "deploy_target_path": self.deploy_target_path,
            "target_scope": self.target_scope,
            "candidate_targets": list(self.candidate_targets),
            "recoverability_status": self.recoverability_status,
            "historical_evidence": dict(self.historical_evidence),
            "project_classification": dict(self.project_classification),
            "subject_selection_reason": self.subject_selection_reason,
        }
        return payload

    def is_library_mode(self) -> bool:
        """True when the project is a library/whitebox target with no running process."""
        project_role = self.project_classification.get("project_role", "")
        return (
            self.deployment_status in {"library-ready", "whitebox-ready"}
            or project_role in {"library", "toolchain"}
        )

    def is_env_ready(self) -> bool:
        verification_can_verify = self.verification_ready.get("can_verify")
        if verification_can_verify is True:
            return not self.requires_manual_review and self.deployment_status in {
                "ready",
                "deployed",
                "validated",
                "library-ready",
                "whitebox-ready",
            }

        # Library bypass: only build success required — no running process expected.
        if self.is_library_mode():
            return (
                self.environment_confirmed
                and not self.requires_manual_review
                and self.build_status == "success"
            )

        return (
            self.environment_confirmed
            and not self.requires_manual_review
            and self.build_status == "success"
            and self.run_status == "success"
        )

    def is_recoverable(self) -> bool:
        return self.recoverability_status == "stopped-but-recoverable"

    def has_candidate_targets(self) -> bool:
        return len(self.candidate_targets) > 0

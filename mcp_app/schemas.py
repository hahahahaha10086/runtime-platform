from pydantic import BaseModel, ConfigDict, Field
from typing import Any

class DeploymentContextInput(BaseModel):
    """Schema for validating deployment context submitted by the agent."""
    model_config = ConfigDict(extra="allow")

    project_root: str = Field(default="")
    target_project_name: str = Field(default="")
    target_environment: str = Field(default="")
    deployment_status: str = Field(default="")
    deployment_strategy: str = Field(default="")
    selected_entrypoint: str = Field(default="")
    entrypoint_candidates: list[str] = Field(default_factory=list)
    listen_host: str = Field(default="127.0.0.1")
    listen_port: int | None = Field(default=None)
    base_url: str = Field(default="")
    pid: int | None = Field(default=None)
    process_name: str = Field(default="")
    dependencies: dict[str, Any] = Field(default_factory=dict)
    auth: dict[str, Any] = Field(default_factory=dict)
    verification_ready: dict[str, Any] = Field(default_factory=dict)
    requires_manual_review: bool = Field(default=False)
    environment_confirmed: bool = Field(default=False)
    build_status: str = Field(default="not_started")
    run_status: str = Field(default="not_started")
    healthcheck_status: str = Field(default="not_started")
    failure_category: str = Field(default="")
    recoverability_status: str = Field(default="unknown")
    project_classification: dict[str, Any] = Field(default_factory=dict)
    raw_evidence_locations: list[str] = Field(default_factory=list)
    risk_notes: list[str] = Field(default_factory=list)


class ResultInput(BaseModel):
    """Schema for validating deploy or validation results submitted by the agent."""
    model_config = ConfigDict(extra="allow")

    task_id: str
    status: str = Field(default="")
    summary: str = Field(default="")
    findings: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    failure_reason: str = Field(default="")
    deploy_failure_category: str = Field(default="")
    verdict: str = Field(default="")
    access_type: str = Field(default="")
    suggested_next_action: str = Field(default="")
    bypass_signals: list[str] = Field(default_factory=list)

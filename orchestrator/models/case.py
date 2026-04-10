from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


@dataclass(slots=True)
class CaseModel:
    case_id: str
    normalized_claim: str = ""
    boundary_type: str = ""
    preconditions: list[str] = field(default_factory=list)
    success_signals: list[str] = field(default_factory=list)
    validation_mode: str = "blackbox"
    safety_level: str = "safe-probe"
    state: str = "new"
    verdict: str = "inconclusive"
    value_rating: str = ""
    notes: list[str] = field(default_factory=list)
    retry_count: int = 0
    escalation_level: str = "none"
    deploy_failure_category: str = ""
    access_type: str = ""
    source_materials: list[str] = field(default_factory=list)
    last_result_status: str = "not_started"

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CaseModel":
        return cls(
            case_id=str(data.get("case_id", "")),
            normalized_claim=str(data.get("normalized_claim", "")),
            boundary_type=str(data.get("boundary_type", "")),
            preconditions=_as_list(data.get("preconditions")),
            success_signals=_as_list(data.get("success_signals")),
            validation_mode=str(data.get("validation_mode", "blackbox")),
            safety_level=str(data.get("safety_level", "safe-probe")),
            state=str(data.get("state", "new")),
            verdict=str(data.get("verdict", "inconclusive")),
            value_rating=str(data.get("value_rating", "")),
            notes=_as_list(data.get("notes")),
            retry_count=int(data.get("retry_count", 0) or 0),
            escalation_level=str(data.get("escalation_level", "none")),
            deploy_failure_category=str(data.get("deploy_failure_category", "")),
            access_type=str(data.get("access_type", "")),
            source_materials=_as_list(data.get("source_materials")),
            last_result_status=str(data.get("last_result_status", "not_started")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "normalized_claim": self.normalized_claim,
            "boundary_type": self.boundary_type,
            "preconditions": list(self.preconditions),
            "success_signals": list(self.success_signals),
            "validation_mode": self.validation_mode,
            "safety_level": self.safety_level,
            "state": self.state,
            "verdict": self.verdict,
            "value_rating": self.value_rating,
            "notes": list(self.notes),
            "retry_count": self.retry_count,
            "escalation_level": self.escalation_level,
            "deploy_failure_category": self.deploy_failure_category,
            "access_type": self.access_type,
            "source_materials": list(self.source_materials),
            "last_result_status": self.last_result_status,
        }

    def increment_retry(self) -> None:
        self.retry_count += 1

    def set_state(self, state: str) -> None:
        self.state = state

    def set_verdict(self, verdict: str) -> None:
        self.verdict = verdict


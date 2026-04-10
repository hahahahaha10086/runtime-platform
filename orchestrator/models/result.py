from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


def _as_list_of_dicts(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, list):
        return [dict(item) if isinstance(item, Mapping) else {"value": item} for item in value]
    return [{"value": value}]


def _as_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    return [str(value)]


@dataclass(slots=True)
class ResultModel:
    task_id: str
    status: str = ""
    summary: str = ""
    findings: list[dict[str, Any]] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    failure_reason: str = ""
    # deploy-side: env-failure | strategy-failure | unrecoverable | precondition-not-met
    deploy_failure_category: str = ""
    # validate-side: confirmed | likely | inconclusive | rejected
    verdict: str = ""
    # validate-side: e.g. "code-exec @ container as service-account"
    access_type: str = ""
    suggested_next_action: str = ""
    output_files: list[str] = field(default_factory=list)
    confidence: float = 0.0
    # Phase 3: defense-bypass signals (class-load, gadget-trigger, etc.)
    # Populated by agent when the defense perimeter is pierced but end-of-chain
    # execution is blocked (e.g. high-JDK SecurityManager, missing callback).
    # Non-empty bypass_signals are sufficient for verdict=confirmed regardless
    # of whether full RCE was achieved.
    bypass_signals: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ResultModel":
        return cls(
            task_id=str(data.get("task_id", "")),
            status=str(data.get("status", "")),
            summary=str(data.get("summary", "")),
            findings=_as_list_of_dicts(data.get("findings")),
            evidence=_as_list_of_dicts(data.get("evidence")),
            failure_reason=str(data.get("failure_reason", "")),
            deploy_failure_category=str(data.get("deploy_failure_category", "")),
            verdict=str(data.get("verdict", "")),
            access_type=str(data.get("access_type", "")),
            suggested_next_action=str(data.get("suggested_next_action", "")),
            output_files=[str(item) for item in data.get("output_files", []) or []],
            confidence=float(data.get("confidence", 0.0) or 0.0),
            bypass_signals=_as_str_list(data.get("bypass_signals")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "status": self.status,
            "summary": self.summary,
            "findings": list(self.findings),
            "evidence": list(self.evidence),
            "failure_reason": self.failure_reason,
            "deploy_failure_category": self.deploy_failure_category,
            "verdict": self.verdict,
            "access_type": self.access_type,
            "suggested_next_action": self.suggested_next_action,
            "output_files": list(self.output_files),
            "confidence": self.confidence,
            "bypass_signals": list(self.bypass_signals),
        }

    def has_bypass_signals(self) -> bool:
        """True when the agent has observed defense-perimeter breach signals."""
        return bool(self.bypass_signals)



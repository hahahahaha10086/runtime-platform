from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(slots=True)
class RunModel:
    run_id: str
    case_id: str
    task_id: str = ""
    phase: str = ""
    task_type: str = ""
    status: str = "pending"
    retry_count: int = 0
    retry_scope: str = "none"
    escalation_level: str = "none"
    instruction_path: str = "instructions/next_instruction.md"
    result_path: str = "results/result.json"
    started_at: str = ""
    finished_at: str = ""
    last_error: str = ""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "RunModel":
        return cls(
            run_id=str(data.get("run_id", "")),
            case_id=str(data.get("case_id", "")),
            task_id=str(data.get("task_id", "")),
            phase=str(data.get("phase", "")),
            task_type=str(data.get("task_type", "")),
            status=str(data.get("status", "pending")),
            retry_count=int(data.get("retry_count", 0) or 0),
            retry_scope=str(data.get("retry_scope", "none")),
            escalation_level=str(data.get("escalation_level", "none")),
            instruction_path=str(
                data.get("instruction_path", "instructions/next_instruction.md")
            ),
            result_path=str(data.get("result_path", "results/result.json")),
            started_at=str(data.get("started_at", "")),
            finished_at=str(data.get("finished_at", "")),
            last_error=str(data.get("last_error", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "case_id": self.case_id,
            "task_id": self.task_id,
            "phase": self.phase,
            "task_type": self.task_type,
            "status": self.status,
            "retry_count": self.retry_count,
            "retry_scope": self.retry_scope,
            "escalation_level": self.escalation_level,
            "instruction_path": self.instruction_path,
            "result_path": self.result_path,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "last_error": self.last_error,
        }


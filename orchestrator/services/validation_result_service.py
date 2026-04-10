"""ValidationResultService — domain logic for validation result management.

Responsibilities:
- Persist a structured result submitted by the validate service
- Read results and extract the final verdict / confidence
- Enforce ownership (run must belong to case)
"""
from __future__ import annotations

from typing import Any

from ..models.result import ResultModel
from ..repositories.run_repo import RunRepository
from ..repositories.validation_result_repo import ValidationResultRepository
from ..services.sqlite_store import SQLiteRuntimeStore

# Maps result status values to human-readable outcome labels
_STATUS_LABELS = {
    "succeeded": "validation passed",
    "failed": "validation failed",
    "inconclusive": "inconclusive",
    "blocked": "blocked by environment",
}


class ResultNotFoundError(Exception):
    pass


class ResultOwnershipError(Exception):
    pass


class ValidationResultService:
    """Domain service for validation result management."""

    def __init__(self, store: SQLiteRuntimeStore) -> None:
        self._repo = ValidationResultRepository(store)
        self._run_repo = RunRepository(store)
        self._store = store

    # ------------------------------------------------------------------ submit

    def submit(
        self,
        case_id: str,
        run_id: str,
        result_data: dict[str, Any],
    ) -> ResultModel:
        """Parse, validate ownership, and persist a validation result.

        Raises ``ResultOwnershipError`` if run does not belong to case.
        """
        run = self._run_repo.get_by_run_id(run_id)
        if run is not None and run.case_id != case_id:
            raise ResultOwnershipError(
                f"Run '{run_id}' belongs to case '{run.case_id}', not '{case_id}'"
            )

        model = ResultModel.from_dict(result_data)
        self._repo.upsert(model, case_id=case_id, run_id=run_id)

        self._store.record_tool_invocation(
            tool_name="submit_validation_result",
            status="success",
            request_payload={"case_id": case_id, "run_id": run_id},
            response_summary=(
                f"status={model.status} verdict={model.verdict} "
                f"confidence={model.confidence:.2f}"
            ),
            case_id=case_id,
            run_id=run_id,
        )
        return model

    # ------------------------------------------------------------------ reads

    def get(self, case_id: str, run_id: str) -> ResultModel:
        """Return the result for (case_id, run_id).

        Falls back to the most recent result for the case.
        Raises ``ResultNotFoundError`` if nothing found.
        """
        result = self._repo.get_by_run(case_id, run_id)
        if result is None:
            result = self._repo.get_latest_by_case(case_id)
        if result is None:
            raise ResultNotFoundError(
                f"No validation result found for case '{case_id}'"
            )
        return result

    def get_or_none(self, case_id: str, run_id: str) -> ResultModel | None:
        """Return the result or ``None`` if not found."""
        result = self._repo.get_by_run(case_id, run_id)
        if result is None:
            result = self._repo.get_latest_by_case(case_id)
        return result

    def list_for_case(self, case_id: str) -> list[ResultModel]:
        """Return all results for *case_id* in creation order."""
        return self._repo.list_by_case(case_id)

    # ------------------------------------------------------------------ verdict extraction

    def extract_verdict(self, case_id: str, run_id: str) -> dict[str, Any]:
        """Extract the structured verdict summary from the latest result.

        Returns a dict with ``verdict``, ``confidence``, ``status``,
        ``outcome_label``, and ``suggested_next_action``.
        """
        result = self.get(case_id, run_id)
        return {
            "verdict": result.verdict,
            "confidence": result.confidence,
            "status": result.status,
            "outcome_label": _STATUS_LABELS.get(result.status, result.status),
            "suggested_next_action": result.suggested_next_action,
            "failure_reason": result.failure_reason,
            "access_type": result.access_type,
        }

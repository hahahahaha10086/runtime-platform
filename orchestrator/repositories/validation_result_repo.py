from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from ..models.result import ResultModel

if TYPE_CHECKING:
    from ..services.sqlite_store import SQLiteRuntimeStore


class ValidationResultRepository:
    """Read/write access for the `validation_results` table."""

    def __init__(self, store: "SQLiteRuntimeStore") -> None:
        self._store = store

    # ------------------------------------------------------------------ write

    def upsert(
        self,
        result: ResultModel,
        *,
        case_id: str,
        run_id: str,
    ) -> None:
        """Insert or update the validation result for *(case_id, run_id)*."""
        self._store.save_validation_result(result, case_id=case_id, run_id=run_id)

    # ------------------------------------------------------------------ read

    def get_by_run(self, case_id: str, run_id: str) -> ResultModel | None:
        """Return the validation result for *(case_id, run_id)*, or ``None``."""
        row = self._store._conn.execute(
            "SELECT * FROM validation_results WHERE case_id = ? AND run_id = ?",
            (case_id, run_id),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    def list_by_case(self, case_id: str) -> list[ResultModel]:
        """Return all validation results for *case_id* in creation order."""
        rows = self._store._conn.execute(
            "SELECT * FROM validation_results WHERE case_id = ? ORDER BY created_at",
            (case_id,),
        ).fetchall()
        return [self._row_to_model(r) for r in rows]

    def get_latest_by_case(self, case_id: str) -> ResultModel | None:
        """Return the most recently written result for *case_id*."""
        row = self._store._conn.execute(
            """SELECT * FROM validation_results
               WHERE case_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1""",
            (case_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    # ----------------------------------------------------------- internal

    @staticmethod
    def _row_to_model(row: object) -> ResultModel:
        d = dict(row)

        def _j(key: str, default: Any) -> Any:
            raw = d.get(key)
            if raw is None:
                return default
            try:
                return json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                return default

        return ResultModel(
            task_id=d.get("task_id", ""),
            status=d.get("status", ""),
            summary=d.get("summary", ""),
            findings=_j("findings_json", []),
            evidence=_j("evidence_json", []),
            failure_reason=d.get("failure_reason", ""),
            deploy_failure_category=d.get("deploy_failure_category", ""),
            verdict=d.get("verdict", ""),
            access_type=d.get("access_type", ""),
            suggested_next_action=d.get("suggested_next_action", ""),
            output_files=_j("output_files_json", []),
            confidence=float(d.get("confidence") or 0.0),
        )

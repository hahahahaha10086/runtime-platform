from __future__ import annotations

import json
from typing import TYPE_CHECKING

from ..models.case import CaseModel

if TYPE_CHECKING:
    from ..services.sqlite_store import SQLiteRuntimeStore


class CaseRepository:
    """Read/write access for the `cases` table.

    Wraps ``SQLiteRuntimeStore`` so callers never touch raw SQL.
    """

    def __init__(self, store: "SQLiteRuntimeStore") -> None:
        self._store = store

    # ------------------------------------------------------------------ write

    def upsert(self, case: CaseModel) -> None:
        """Insert or update a case row."""
        self._store.save_case(case)

    # ------------------------------------------------------------------ read

    def get_by_id(self, case_id: str) -> CaseModel | None:
        """Return ``CaseModel`` for *case_id*, or ``None`` if not found."""
        row = self._store._conn.execute(
            "SELECT * FROM cases WHERE case_id = ?", (case_id,)
        ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    def list_by_state(self, state: str) -> list[CaseModel]:
        """Return all cases in the given *state*."""
        rows = self._store._conn.execute(
            "SELECT * FROM cases WHERE state = ? ORDER BY created_at", (state,)
        ).fetchall()
        return [self._row_to_model(r) for r in rows]

    def list_all(self) -> list[CaseModel]:
        """Return all cases ordered by creation time."""
        rows = self._store._conn.execute(
            "SELECT * FROM cases ORDER BY created_at"
        ).fetchall()
        return [self._row_to_model(r) for r in rows]

    # ----------------------------------------------------------- internal

    @staticmethod
    def _row_to_model(row: object) -> CaseModel:
        d = dict(row)
        return CaseModel(
            case_id=d["case_id"],
            normalized_claim=d.get("normalized_claim", ""),
            boundary_type=d.get("boundary_type", ""),
            preconditions=json.loads(d.get("preconditions_json") or "[]"),
            success_signals=json.loads(d.get("success_signals_json") or "[]"),
            validation_mode=d.get("validation_mode", "blackbox"),
            safety_level=d.get("safety_level", "safe-probe"),
            state=d.get("state", "new"),
            verdict=d.get("verdict", "inconclusive"),
            value_rating=d.get("value_rating", ""),
            notes=json.loads(d.get("notes_json") or "[]"),
            retry_count=int(d.get("retry_count") or 0),
            escalation_level=d.get("escalation_level", "none"),
            deploy_failure_category=d.get("deploy_failure_category", ""),
            access_type=d.get("access_type", ""),
            source_materials=json.loads(d.get("source_materials_json") or "[]"),
            last_result_status=d.get("last_result_status", "not_started"),
        )

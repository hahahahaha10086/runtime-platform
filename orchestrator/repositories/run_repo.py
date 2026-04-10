from __future__ import annotations

from typing import TYPE_CHECKING

from ..models.run import RunModel

if TYPE_CHECKING:
    from ..services.sqlite_store import SQLiteRuntimeStore


class RunRepository:
    """Read/write access for the `runs` table."""

    def __init__(self, store: "SQLiteRuntimeStore") -> None:
        self._store = store

    # ------------------------------------------------------------------ write

    def upsert(self, run: RunModel) -> None:
        """Insert or update a run row."""
        self._store.save_run(run)

    # ------------------------------------------------------------------ read

    def get_by_run_id(self, run_id: str) -> RunModel | None:
        """Return ``RunModel`` for *run_id*, or ``None`` if not found."""
        row = self._store._conn.execute(
            "SELECT * FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    def get_latest_by_case(self, case_id: str) -> RunModel | None:
        """Return the most recently created run for *case_id*."""
        row = self._store._conn.execute(
            "SELECT * FROM runs WHERE case_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (case_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    def list_by_case(self, case_id: str) -> list[RunModel]:
        """Return all runs for *case_id* in creation order."""
        rows = self._store._conn.execute(
            "SELECT * FROM runs WHERE case_id = ? ORDER BY created_at",
            (case_id,),
        ).fetchall()
        return [self._row_to_model(r) for r in rows]

    def list_pending(self) -> list[RunModel]:
        """Return all runs currently in ``waiting_for_agent`` status."""
        rows = self._store._conn.execute(
            "SELECT * FROM runs WHERE status = 'waiting_for_agent' ORDER BY created_at"
        ).fetchall()
        return [self._row_to_model(r) for r in rows]

    # ----------------------------------------------------------- internal

    @staticmethod
    def _row_to_model(row: object) -> RunModel:
        d = dict(row)
        return RunModel(
            run_id=d["run_id"],
            case_id=d["case_id"],
            task_id=d.get("task_id", ""),
            phase=d.get("phase", ""),
            task_type=d.get("task_type", ""),
            status=d.get("status", "pending"),
            retry_count=int(d.get("retry_count") or 0),
            retry_scope=d.get("retry_scope", "none"),
            escalation_level=d.get("escalation_level", "none"),
            instruction_path=d.get("instruction_path", "instructions/next_instruction.md"),
            result_path=d.get("result_path", "results/result.json"),
            started_at=d.get("started_at", ""),
            finished_at=d.get("finished_at", ""),
            last_error=d.get("last_error", ""),
        )

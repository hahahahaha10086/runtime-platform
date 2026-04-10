from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..services.sqlite_store import SQLiteRuntimeStore


@dataclass(slots=True)
class StateTransitionRecord:
    """A single state-machine transition event."""

    case_id: str
    to_state: str
    from_state: str = ""
    reason: str = ""
    trigger_source: str = "orchestrator"
    trigger_ref: str = ""


class StateTransitionRepository:
    """Append-only audit log for case state transitions.

    This table is the authoritative history of how a case moved through states.
    It is written on every ``orchestrator`` state change and never updated.
    """

    def __init__(self, store: "SQLiteRuntimeStore") -> None:
        self._store = store

    # ------------------------------------------------------------------ write

    def record(self, transition: StateTransitionRecord) -> None:
        """Append a new state transition to the audit log."""
        self._store.record_state_transition(
            case_id=transition.case_id,
            from_state=transition.from_state,
            to_state=transition.to_state,
            reason=transition.reason,
            trigger_source=transition.trigger_source,
            trigger_ref=transition.trigger_ref,
        )

    # ------------------------------------------------------------------ read

    def list_by_case(self, case_id: str) -> list[StateTransitionRecord]:
        """Return the full transition history for *case_id* in time order."""
        rows = self._store._conn.execute(
            "SELECT * FROM state_transitions WHERE case_id = ? ORDER BY created_at",
            (case_id,),
        ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def get_latest(self, case_id: str) -> StateTransitionRecord | None:
        """Return the most recent transition for *case_id*, or ``None``."""
        row = self._store._conn.execute(
            """SELECT * FROM state_transitions
               WHERE case_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1""",
            (case_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_record(row)

    # ----------------------------------------------------------- internal

    @staticmethod
    def _row_to_record(row: object) -> StateTransitionRecord:
        d = dict(row)
        return StateTransitionRecord(
            case_id=d["case_id"],
            to_state=d["to_state"],
            from_state=d.get("from_state") or "",
            reason=d.get("reason") or "",
            trigger_source=d.get("trigger_source") or "orchestrator",
            trigger_ref=d.get("trigger_ref") or "",
        )

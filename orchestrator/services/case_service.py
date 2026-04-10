"""CaseService — business logic for case lifecycle.

Responsibilities:
- Create a case (idempotent, raises if already exists)
- Read a case (raises if not found)
- Update case state (validates new state, writes audit trail)
- Update verdict, retry count, escalation level
- List cases

All state changes that should be audited go through ``update_state``,
not through the repository directly.
"""
from __future__ import annotations

from ..models.case import CaseModel
from ..repositories.case_repo import CaseRepository
from ..services.sqlite_store import SQLiteRuntimeStore

VALID_STATES = {
    "new", "triaged", "env-ready", "testing",
    "confirmed", "rejected", "parked", "manual-review",
}
TERMINAL_STATES = {"confirmed", "rejected", "parked", "manual-review"}


class CaseNotFoundError(Exception):
    pass


class CaseAlreadyExistsError(Exception):
    pass


class InvalidStateTransitionError(Exception):
    pass


class CaseService:
    """Domain service for case lifecycle management.

    This is the single authoritative place for business rules about cases.
    MCP tools and OrchestratorService both delegate to this service.
    """

    def __init__(self, store: SQLiteRuntimeStore) -> None:
        self._repo = CaseRepository(store)
        self._store = store

    # ------------------------------------------------------------------ create

    def create(
        self,
        case_id: str,
        *,
        normalized_claim: str = "",
        boundary_type: str = "",
        validation_mode: str = "blackbox",
        safety_level: str = "safe-probe",
        source_materials: list[str] | None = None,
    ) -> CaseModel:
        """Create a new case.  Raises ``CaseAlreadyExistsError`` if it exists."""
        if self._repo.get_by_id(case_id) is not None:
            raise CaseAlreadyExistsError(f"Case '{case_id}' already exists")

        case = CaseModel(
            case_id=case_id,
            normalized_claim=normalized_claim,
            boundary_type=boundary_type,
            validation_mode=validation_mode,
            safety_level=safety_level,
            source_materials=source_materials or [],
            state="new",
        )
        self._repo.upsert(case)
        return case

    def get_or_create(self, case_id: str, **kwargs) -> CaseModel:
        """Return existing case or create with defaults if not found."""
        case = self._repo.get_by_id(case_id)
        if case is not None:
            return case
        return self.create(case_id, **kwargs)

    # ------------------------------------------------------------------ read

    def get(self, case_id: str) -> CaseModel:
        """Return the case.  Raises ``CaseNotFoundError`` if not found."""
        case = self._repo.get_by_id(case_id)
        if case is None:
            raise CaseNotFoundError(f"Case '{case_id}' not found")
        return case

    def list_all(self) -> list[CaseModel]:
        return self._repo.list_all()

    def list_by_state(self, state: str) -> list[CaseModel]:
        return self._repo.list_by_state(state)

    # ------------------------------------------------------------------ update

    def update_state(
        self,
        case_id: str,
        new_state: str,
        *,
        reason: str = "",
        trigger_source: str = "orchestrator",
    ) -> CaseModel:
        """Transition a case to ``new_state`` and write an audit record.

        Raises ``InvalidStateTransitionError`` for unknown or no-op transitions.
        """
        if new_state not in VALID_STATES:
            raise InvalidStateTransitionError(
                f"Unknown state '{new_state}'. Valid states: {sorted(VALID_STATES)}"
            )
        case = self.get(case_id)
        if case.state == new_state:
            return case  # idempotent — no audit record

        old_state = case.state
        case.set_state(new_state)
        self._repo.upsert(case)
        self._store.record_state_transition(
            case_id=case_id,
            from_state=old_state,
            to_state=new_state,
            reason=reason,
            trigger_source=trigger_source,
        )
        return case

    def update_verdict(self, case_id: str, verdict: str) -> CaseModel:
        """Set the verdict on an existing case."""
        case = self.get(case_id)
        case.set_verdict(verdict)
        self._repo.upsert(case)
        return case

    def increment_retry(self, case_id: str) -> CaseModel:
        """Increment the global retry counter on a case."""
        case = self.get(case_id)
        case.increment_retry()
        self._repo.upsert(case)
        return case

    def set_escalation_level(self, case_id: str, level: str) -> CaseModel:
        """Set ``escalation_level`` (e.g. ``whitebox``, ``manual``)."""
        case = self.get(case_id)
        case.escalation_level = level
        self._repo.upsert(case)
        return case

    def is_terminal(self, case_id: str) -> bool:
        """Return ``True`` if the case is in a terminal state."""
        case = self.get(case_id)
        return case.state in TERMINAL_STATES

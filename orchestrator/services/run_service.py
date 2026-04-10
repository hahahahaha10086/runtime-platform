"""RunService — business logic for run lifecycle.

Responsibilities:
- Create a run for a case (new run_id generated here)
- Transition run status (waiting / consumed / failed)
- Increment retry count within a run
- Query runs
"""
from __future__ import annotations

from ..models.case import CaseModel
from ..models.run import RunModel
from ..repositories.run_repo import RunRepository
from ..services.sqlite_store import SQLiteRuntimeStore
from ..services.state_machine import new_deploy_run, new_validate_run
from ..utils.timestamps import now_iso


class RunNotFoundError(Exception):
    pass


class RunService:
    """Domain service for run lifecycle management."""

    def __init__(self, store: SQLiteRuntimeStore) -> None:
        self._repo = RunRepository(store)

    # ------------------------------------------------------------------ create

    def create_deploy_run(self, case: CaseModel, previous_run: RunModel | None = None) -> RunModel:
        """Create and persist a new deploy run.

        If ``previous_run`` is provided, inherits its retry/escalation counters.
        """
        if previous_run is not None:
            run = new_deploy_run(case, previous_run)
        else:
            from ..services.state_machine import create_initial_run
            run = create_initial_run(case)
        run.status = "pending"
        self._repo.upsert(run)
        return run

    def create_validate_run(self, case: CaseModel, previous_run: RunModel) -> RunModel:
        """Create and persist a new validate run."""
        run = new_validate_run(case, previous_run)
        run.status = "pending"
        self._repo.upsert(run)
        return run

    # ------------------------------------------------------------------ status transitions

    def mark_waiting(self, run_id: str) -> RunModel:
        """Mark the run as waiting for agent result."""
        run = self._get_or_raise(run_id)
        run.status = "waiting_for_agent"
        self._repo.upsert(run)
        return run

    def mark_consumed(self, run_id: str) -> RunModel:
        """Mark the run as consumed (result read successfully)."""
        run = self._get_or_raise(run_id)
        run.status = "consumed"
        run.finished_at = now_iso()
        self._repo.upsert(run)
        return run

    def mark_failed(self, run_id: str, error: str) -> RunModel:
        """Mark the run as failed and record the error message."""
        run = self._get_or_raise(run_id)
        run.status = "failed"
        run.last_error = error
        run.finished_at = now_iso()
        self._repo.upsert(run)
        return run

    def increment_retry(self, run_id: str) -> RunModel:
        """Increment the per-run retry counter."""
        run = self._get_or_raise(run_id)
        run.retry_count += 1
        self._repo.upsert(run)
        return run

    def set_escalation_level(self, run_id: str, level: str) -> RunModel:
        """Set the escalation level on the run (e.g. ``whitebox``)."""
        run = self._get_or_raise(run_id)
        run.escalation_level = level
        self._repo.upsert(run)
        return run

    # ------------------------------------------------------------------ reads

    def get(self, run_id: str) -> RunModel:
        """Return a run by ID. Raises ``RunNotFoundError`` if not found."""
        return self._get_or_raise(run_id)

    def get_latest(self, case_id: str) -> RunModel | None:
        """Return the most recently created run for *case_id*."""
        return self._repo.get_latest_by_case(case_id)

    def list_for_case(self, case_id: str) -> list[RunModel]:
        """Return all runs for *case_id* in creation order."""
        return self._repo.list_by_case(case_id)

    def list_pending(self) -> list[RunModel]:
        """Return all runs in ``waiting_for_agent`` status."""
        return self._repo.list_pending()

    # ------------------------------------------------------------------ internal

    def _get_or_raise(self, run_id: str) -> RunModel:
        run = self._repo.get_by_run_id(run_id)
        if run is None:
            raise RunNotFoundError(f"Run '{run_id}' not found")
        return run

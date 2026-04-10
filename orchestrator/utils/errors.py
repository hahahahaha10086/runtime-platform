from __future__ import annotations


class RuntimePlatformError(Exception):
    """Base error for orchestrator v1."""


class ContractValidationError(RuntimePlatformError):
    """Raised when a contract file is missing or malformed."""


class MissingResultError(RuntimePlatformError):
    """Raised when the current run is waiting for agent output."""


class TaskMismatchError(RuntimePlatformError):
    """Raised when a result file does not match the expected task_id."""


class WorkspaceStateError(RuntimePlatformError):
    """Raised when workspace files are inconsistent or unrecoverable."""


from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..utils.timestamps import now_iso

if TYPE_CHECKING:
    from ..services.sqlite_store import SQLiteRuntimeStore


@dataclass(slots=True)
class ArtifactRecord:
    """Lightweight index entry for a stored artifact (file or object)."""

    case_id: str
    artifact_type: str
    storage_type: str
    storage_path: str
    file_name: str
    run_id: str = ""
    mime_type: str = ""
    size_bytes: int | None = None
    hash: str = ""
    description: str = ""


class ArtifactRepository:
    """Write artifact index entries and read them back.

    Artifact *content* stays on disk (or object storage); only the index
    metadata lives in the DB — in line with the storage architecture principle:
    ``工件正文不进数据库，只存索引``.
    """

    def __init__(self, store: "SQLiteRuntimeStore") -> None:
        self._store = store

    # ------------------------------------------------------------------ write

    def insert_index(self, record: ArtifactRecord) -> str:
        """Insert an artifact index entry; returns the generated artifact id."""
        artifact_id = str(uuid.uuid4())
        self._store._conn.execute(
            """
            INSERT INTO artifacts (
                id, case_id, run_id, artifact_type, storage_type, storage_path,
                file_name, mime_type, size_bytes, hash, description, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                artifact_id,
                record.case_id,
                record.run_id or None,
                record.artifact_type,
                record.storage_type,
                record.storage_path,
                record.file_name,
                record.mime_type or None,
                record.size_bytes,
                record.hash or None,
                record.description or None,
                now_iso(),
            ),
        )
        self._store._conn.commit()
        return artifact_id

    # ------------------------------------------------------------------ read

    def list_by_case(self, case_id: str) -> list[ArtifactRecord]:
        """Return all artifact index entries for *case_id*."""
        rows = self._store._conn.execute(
            "SELECT * FROM artifacts WHERE case_id = ? ORDER BY created_at",
            (case_id,),
        ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def list_by_run(self, run_id: str) -> list[ArtifactRecord]:
        """Return all artifact index entries for *run_id*."""
        rows = self._store._conn.execute(
            "SELECT * FROM artifacts WHERE run_id = ? ORDER BY created_at",
            (run_id,),
        ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def list_by_type(self, case_id: str, artifact_type: str) -> list[ArtifactRecord]:
        """Return artifact entries filtered by *artifact_type*."""
        rows = self._store._conn.execute(
            """SELECT * FROM artifacts
               WHERE case_id = ? AND artifact_type = ? ORDER BY created_at""",
            (case_id, artifact_type),
        ).fetchall()
        return [self._row_to_record(r) for r in rows]

    # ----------------------------------------------------------- internal

    @staticmethod
    def _row_to_record(row: object) -> ArtifactRecord:
        d = dict(row)
        return ArtifactRecord(
            case_id=d["case_id"],
            artifact_type=d["artifact_type"],
            storage_type=d["storage_type"],
            storage_path=d["storage_path"],
            file_name=d["file_name"],
            run_id=d.get("run_id") or "",
            mime_type=d.get("mime_type") or "",
            size_bytes=d.get("size_bytes"),
            hash=d.get("hash") or "",
            description=d.get("description") or "",
        )

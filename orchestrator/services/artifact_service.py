"""ArtifactService — domain logic for artifact registration and retrieval.

Responsibilities:
- Register an artifact index entry (file content stays on disk)
- Auto-detect file size and compute a content hash when registering from a Path
- List artifacts by case, run, or type
- Resolve storage paths to absolute paths

Design principle (storage architecture §13):
  "DB 管状态，Artifact Storage 管工件，Workspace 管调试镜像"
  The DB only stores the index; file content is never written to the DB.
"""
from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from typing import Any

from ..repositories.artifact_repo import ArtifactRecord, ArtifactRepository
from ..services.sqlite_store import SQLiteRuntimeStore
from ..storage.base import ArtifactStore


# Default MIME type when auto-detection fails
_FALLBACK_MIME = "application/octet-stream"


class ArtifactService:
    """Domain service for artifact index management."""

    def __init__(self, store: SQLiteRuntimeStore, artifact_store: ArtifactStore | None = None) -> None:
        self._repo = ArtifactRepository(store)
        self._store = artifact_store

    # ------------------------------------------------------------------ register

    def register(
        self,
        case_id: str,
        artifact_type: str,
        storage_path: str,
        file_name: str,
        *,
        run_id: str = "",
        storage_type: str = "local_fs",
        mime_type: str = "",
        size_bytes: int | None = None,
        description: str = "",
    ) -> str:
        """Register an artifact index entry and return its generated artifact_id."""
        record = ArtifactRecord(
            case_id=case_id,
            artifact_type=artifact_type,
            storage_type=storage_type,
            storage_path=storage_path,
            file_name=file_name,
            run_id=run_id,
            mime_type=mime_type,
            size_bytes=size_bytes,
            description=description,
        )
        return self._repo.insert_index(record)

    def register_from_path(
        self,
        case_id: str,
        artifact_type: str,
        path: Path,
        *,
        run_id: str = "",
        description: str = "",
    ) -> str:
        """Register a local file artifact, auto-detecting size, hash, and MIME type.

        The file must exist — this method reads its metadata but does NOT
        move or copy the file.

        Returns the generated artifact_id.
        """
        if not path.exists():
            raise FileNotFoundError(f"Artifact path does not exist: {path}")

        size_bytes = path.stat().st_size
        mime_type, _ = mimetypes.guess_type(str(path))
        mime_type = mime_type or _FALLBACK_MIME
        content_hash = _sha256(path)

        record = ArtifactRecord(
            case_id=case_id,
            artifact_type=artifact_type,
            storage_type="local_fs",
            storage_path=str(path),
            file_name=path.name,
            run_id=run_id,
            mime_type=mime_type,
            size_bytes=size_bytes,
            hash=content_hash,
            description=description,
        )
        return self._repo.insert_index(record)

    def store_and_register(
        self,
        case_id: str,
        artifact_type: str,
        key: str,
        data: bytes,
        *,
        run_id: str = "",
        mime_type: str = "",
        description: str = "",
    ) -> str:
        """Store the *data* in the backing ArtifactStore and register the index.

        Raises ``RuntimeError`` if no ArtifactStore was injected into this service.
        """
        if self._store is None:
            raise RuntimeError("ArtifactService was initialized without an ArtifactStore")

        # 1. Write the content
        storage_path = self._store.put(key, data)

        # 2. Extract metadata
        h = hashlib.sha256()
        h.update(data)
        content_hash = h.hexdigest()
        file_name = Path(key).name
        
        if not mime_type:
            mime_type, _ = mimetypes.guess_type(key)
        mime_type = mime_type or _FALLBACK_MIME

        # 3. Register the index
        return self.register(
            case_id=case_id,
            artifact_type=artifact_type,
            storage_path=storage_path,
            file_name=file_name,
            run_id=run_id,
            storage_type=self._store.storage_type,
            mime_type=mime_type,
            size_bytes=len(data),
            description=description,
        )

    # ------------------------------------------------------------------ reads

    def list_for_case(
        self,
        case_id: str,
        artifact_type: str = "",
    ) -> list[dict[str, Any]]:
        """Return artifact index entries for *case_id* as dicts.

        Pass ``artifact_type`` to filter; omit for all types.
        """
        if artifact_type:
            records = self._repo.list_by_type(case_id, artifact_type)
        else:
            records = self._repo.list_by_case(case_id)
        return [_record_to_dict(r) for r in records]

    def list_for_run(self, run_id: str) -> list[dict[str, Any]]:
        """Return all artifact index entries for *run_id* as dicts."""
        records = self._repo.list_by_run(run_id)
        return [_record_to_dict(r) for r in records]

    def resolve_paths(self, case_id: str) -> list[Path]:
        """Return ``Path`` objects for all local_fs artifacts of a case.

        Non-``local_fs`` entries are skipped.
        """
        records = self._repo.list_by_case(case_id)
        return [
            Path(r.storage_path)
            for r in records
            if r.storage_type == "local_fs"
        ]


# ── internal helpers ──────────────────────────────────────────────────────────

def _sha256(path: Path, chunk: int = 65536) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _record_to_dict(r: ArtifactRecord) -> dict[str, Any]:
    return {
        "artifact_type": r.artifact_type,
        "storage_type": r.storage_type,
        "storage_path": r.storage_path,
        "file_name": r.file_name,
        "run_id": r.run_id,
        "mime_type": r.mime_type,
        "size_bytes": r.size_bytes,
        "hash": r.hash,
        "description": r.description,
    }

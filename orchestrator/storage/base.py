"""ArtifactStore — abstract base class for artifact content storage.

This is the single interface that separates business logic from storage backend.
All writes to artifact content go through an ``ArtifactStore`` implementation.
The DB only receives the index entry (path / metadata), never the bytes.

Switching from local disk to MinIO / S3 requires:
1. Instantiate ``MinIOArtifactStore`` instead of ``LocalFSArtifactStore``
2. Inject it into ``ArtifactService(store, artifact_store=...)``
3. Zero changes to any service, repository, or MCP tool.

Design principle (storage architecture §13):
  "DB 管状态，Artifact Storage 管工件，Workspace 管调试镜像"
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class ArtifactStore(ABC):
    """Protocol for reading and writing artifact content.

    Implementations must be thread-safe for concurrent reads.  Writes are
    single-writer; callers are responsible for write ordering.
    """

    @abstractmethod
    def put(self, key: str, data: bytes) -> str:
        """Persist *data* under *key*; return the stable ``storage_path``.

        ``key`` is a relative identifier within the store's namespace
        (e.g. ``"CASE-001/evidence/poc.py"`` or ``"case-001/deploy.log"``).

        The returned ``storage_path`` is the canonical identifier that will
        be indexed in the DB.  For local_fs it is the absolute path; for
        object stores it is the full ``s3://bucket/key`` URL.
        """

    @abstractmethod
    def get(self, storage_path: str) -> bytes:
        """Return the raw bytes of the artifact at *storage_path*.

        Raises ``FileNotFoundError`` if the artifact does not exist.
        """

    @abstractmethod
    def exists(self, storage_path: str) -> bool:
        """Return ``True`` if an artifact exists at *storage_path*."""

    @abstractmethod
    def delete(self, storage_path: str) -> None:
        """Remove the artifact at *storage_path*.

        Implementations should be idempotent — deleting a non-existent
        artifact must not raise.
        """

    @abstractmethod
    def url_for(self, storage_path: str) -> str:
        """Return a human/agent-accessible URL for *storage_path*.

        For local_fs this is a ``file://`` URL; for object stores it is
        a pre-signed URL or the public endpoint URL.
        """

    @property
    @abstractmethod
    def storage_type(self) -> str:
        """Short identifier for this backend (e.g. ``local_fs``, ``minio``)."""

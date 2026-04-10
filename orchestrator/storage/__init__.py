from __future__ import annotations

from .base import ArtifactStore
from .local_fs import LocalFSArtifactStore

__all__ = [
    "ArtifactStore",
    "LocalFSArtifactStore",
]

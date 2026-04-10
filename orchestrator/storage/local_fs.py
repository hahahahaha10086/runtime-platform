"""LocalFSArtifactStore — default implementation of ArtifactStore.

Writes artifacts to a flat or nested directory structure on the local disk.
"""
from __future__ import annotations

import os
from pathlib import Path

from .base import ArtifactStore


class LocalFSArtifactStore(ArtifactStore):
    """Local filesystem implementation of ArtifactStore.

    Uses a configurable base directory.
    """

    def __init__(self, root_dir: Path) -> None:
        self._root = Path(root_dir).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, data: bytes) -> str:
        # Prevent path traversal outside the root directory
        target_path = (self._root / key).resolve()
        if not str(target_path).startswith(str(self._root)):
            raise ValueError(f"Invalid artifact key (path traversal detected): {key}")

        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)
        return str(target_path)

    def get(self, storage_path: str) -> bytes:
        path = Path(storage_path)
        if not path.is_file():
            raise FileNotFoundError(f"Artifact not found: {storage_path}")
        return path.read_bytes()

    def exists(self, storage_path: str) -> bool:
        return Path(storage_path).is_file()

    def delete(self, storage_path: str) -> None:
        try:
            Path(storage_path).unlink(missing_ok=True)
        except OSError:
            pass

    def url_for(self, storage_path: str) -> str:
        # Convert absolute path to a file:// URI
        # Using pure string manipulation for Windows/POSIX compatibility
        path_str = str(Path(storage_path).resolve())
        # Ensure starts with a slash for file:///
        if not path_str.startswith("/") and os.sep == "\\":
             path_str = "/" + path_str.replace("\\", "/")
        return f"file://{path_str}"

    @property
    def storage_type(self) -> str:
        return "local_fs"

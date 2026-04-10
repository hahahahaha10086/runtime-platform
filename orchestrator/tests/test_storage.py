"""Tests for the ArtifactStore abstraction."""
from __future__ import annotations

import pytest

from ..storage.local_fs import LocalFSArtifactStore


def test_local_fs_artifact_store_crud(tmp_path):
    root = tmp_path / "artifacts"
    store = LocalFSArtifactStore(root)

    # 1. Put
    path = store.put("CASE-001/evidence.txt", b"hello world")
    assert path.endswith("CASE-001/evidence.txt") or path.endswith("CASE-001\\evidence.txt")
    assert path.startswith(str(root))
    assert store.exists(path)

    # 2. Get
    data = store.get(path)
    assert data == b"hello world"

    # 3. URL
    url = store.url_for(path)
    assert url.startswith("file://")
    assert "CASE-001/evidence.txt" in url

    # 4. Delete
    store.delete(path)
    assert not store.exists(path)
    with pytest.raises(FileNotFoundError):
        store.get(path)

    # Idempotent delete
    store.delete(path)


def test_local_fs_prevents_path_traversal(tmp_path):
    root = tmp_path / "safe_dir"
    store = LocalFSArtifactStore(root)

    with pytest.raises(ValueError, match="path traversal"):
        store.put("../outside.txt", b"evil")

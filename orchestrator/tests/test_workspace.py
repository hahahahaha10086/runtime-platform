from __future__ import annotations

import pytest

from pathlib import Path
from .. import config
from ..services.workspace import validate_case_id, ensure_workspace


def test_validate_case_id_accepts_safe_identifiers():
    assert validate_case_id("CASE_001-demo") == "CASE_001-demo"


@pytest.mark.parametrize("case_id", ["../escape", "..\\escape", "CASE/001", "CASE.001", ""])
def test_validate_case_id_rejects_unsafe_identifiers(case_id):
    with pytest.raises(ValueError):
        validate_case_id(case_id)


def test_ensure_workspace_initializes_empty_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT_WORKSPACES_DIR", tmp_path)
    monkeypatch.setattr(config, "WORKSPACE_TEMPLATE_DIR", tmp_path / "template")
    (tmp_path / "template").mkdir()
    
    paths = ensure_workspace("TEST-INIT")
    assert paths.root.exists()
    assert paths.context_dir.exists()
    assert paths.deployment_context_file.exists()
    assert paths.instruction_file.exists()


def test_ensure_workspace_recovers_existing_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT_WORKSPACES_DIR", tmp_path)
    monkeypatch.setattr(config, "WORKSPACE_TEMPLATE_DIR", tmp_path / "template")
    (tmp_path / "template").mkdir()
    
    paths = ensure_workspace("TEST-RECOVER")
    paths2 = ensure_workspace("TEST-RECOVER")
    assert paths.root == paths2.root


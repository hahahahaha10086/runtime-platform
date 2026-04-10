from __future__ import annotations

import json
from pathlib import Path

from .. import config, main
from ..services import sqlite_store as _sqlite_store_module
from ..utils.json_io import load_json_dict


def _run_main(case_id: str, monkeypatch) -> int:
    # Reset in-process singleton so each call gets a fresh store at tmp_path
    monkeypatch.setattr(_sqlite_store_module, "_DEFAULT_STORE", None)
    monkeypatch.setattr("sys.argv", ["orchestrator.main", case_id])
    return main.main()


def test_invalid_result_blocks_progression_until_fixed(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "DEFAULT_WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(
        config,
        "WORKSPACE_TEMPLATE_DIR",
        Path(__file__).resolve().parents[2] / "workspace-template",
    )
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "DEFAULT_STATE_DB_PATH", tmp_path / "data" / "runtime.db")

    case_id = "CASE_MAIN_001"
    assert _run_main(case_id, monkeypatch) == 0

    workspace = config.DEFAULT_WORKSPACES_DIR / case_id
    run_path = workspace / "context" / config.RUN_FILENAME
    result_path = workspace / "results" / config.RESULT_FILENAME

    first_run = load_json_dict(run_path)
    result_path.write_text(
        json.dumps(
            {
                "task_id": "wrong-task-id",
                "status": "succeeded",
                "summary": "bad result",
                "findings": [],
                "evidence": [],
                "failure_reason": "",
                "suggested_next_action": "proceed_to_validation",
                "output_files": [],
                "confidence": 0.9,
            }
        ),
        encoding="utf-8",
    )

    assert _run_main(case_id, monkeypatch) == 1
    blocked_run = load_json_dict(run_path)
    assert blocked_run["task_id"] == first_run["task_id"]
    assert blocked_run["status"] == "failed"
    assert "does not match active task" in blocked_run["last_error"]
    assert result_path.exists()
    assert "结果校验失败" in capsys.readouterr().out  # message from OrchestratorService.advance

    result_path.write_text(
        json.dumps(
            {
                "task_id": first_run["task_id"],
                "status": "succeeded",
                "summary": "deploy succeeded",
                "findings": [],
                "evidence": [],
                "failure_reason": "",
                "suggested_next_action": "proceed_to_validation",
                "output_files": [],
                "confidence": 0.9,
            }
        ),
        encoding="utf-8",
    )

    assert _run_main(case_id, monkeypatch) == 0
    repaired_run = load_json_dict(run_path)
    assert repaired_run["task_id"] != first_run["task_id"]
    assert repaired_run["phase"] == "validate"
    assert repaired_run["status"] == "waiting_for_agent"
    assert config.DEFAULT_STATE_DB_PATH.exists()

from __future__ import annotations

from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parent
RUNTIME_ROOT = PACKAGE_ROOT.parent
WORKSPACE_TEMPLATE_DIR = RUNTIME_ROOT / "workspace-template"
DEFAULT_WORKSPACES_DIR = RUNTIME_ROOT / "workspaces"
DATA_DIR = RUNTIME_ROOT / "data"
STATE_DB_FILENAME = "runtime.db"
DEFAULT_STATE_DB_PATH = DATA_DIR / STATE_DB_FILENAME

CASE_FILENAME = "case.json"
RUN_FILENAME = "run.json"
DEPLOYMENT_CONTEXT_FILENAME = "deployment_context.yaml"
INSTRUCTION_FILENAME = "next_instruction.md"
RESULT_FILENAME = "result.json"

BLACKBOX_RETRY_LIMIT = 3
WHITEBOX_RETRY_LIMIT = 2
DEPLOY_RETRY_LIMIT = 3

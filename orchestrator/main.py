from __future__ import annotations

import argparse

from .services.orchestrator_service import OrchestratorService
from .services.sqlite_store import get_default_store
from .services.workspace import ensure_workspace
from .utils.json_io import load_json_dict, write_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Runtime platform orchestrator v2")
    parser.add_argument("case_id", help="Case ID")
    args = parser.parse_args()

    workspace = ensure_workspace(args.case_id)

    store = get_default_store()
    service = OrchestratorService(store)
    outcome = service.advance(args.case_id, workspace)

    print(outcome.message)
    return 1 if outcome.action == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())

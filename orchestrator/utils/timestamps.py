from __future__ import annotations

from datetime import datetime, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def local_now_iso() -> str:
    return datetime.now().astimezone().isoformat()


def iso_now() -> str:
    return local_now_iso()


def now_iso() -> str:
    return local_now_iso()

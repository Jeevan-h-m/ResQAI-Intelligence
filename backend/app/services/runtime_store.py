"""Atomic JSON file persistence for ResQAI offline demonstration mode."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from threading import RLock
from typing import Any

from backend.app.config import PROJECT_ROOT

RUNTIME_DIR = PROJECT_ROOT / "data" / "runtime"
_LOCK = RLock()


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f"{path.stem}_", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, default=str)
            handle.write("\n")
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


# ---------------------------------------------------------------------------
# Digital Twin operational overrides (offline persistence)
# ---------------------------------------------------------------------------

def twin_overrides_path() -> Path:
    return RUNTIME_DIR / "digital_twin_overrides.json"


def load_twin_overrides() -> dict[str, Any]:
    with _LOCK:
        return _read_json(twin_overrides_path(), {})


def save_twin_overrides(overrides: dict[str, Any]) -> None:
    with _LOCK:
        _atomic_write_json(twin_overrides_path(), overrides)


def clear_twin_overrides() -> None:
    with _LOCK:
        path = twin_overrides_path()
        if path.exists():
            path.unlink()


# ---------------------------------------------------------------------------
# Agent runs
# ---------------------------------------------------------------------------

def agent_runs_path() -> Path:
    return RUNTIME_DIR / "agent_runs.json"


def save_agent_run_local(run_record: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        runs = _read_json(agent_runs_path(), [])
        runs = [r for r in runs if r.get("run_id") != run_record.get("run_id")]
        runs.insert(0, run_record)
        _atomic_write_json(agent_runs_path(), runs[:200])
        return run_record


def get_agent_run_local(run_id: str) -> dict[str, Any] | None:
    with _LOCK:
        runs = _read_json(agent_runs_path(), [])
        for row in runs:
            if row.get("run_id") == run_id:
                return row
        return None


def list_agent_runs_local(limit: int = 50) -> list[dict[str, Any]]:
    with _LOCK:
        runs = _read_json(agent_runs_path(), [])
        return runs[:limit]


# ---------------------------------------------------------------------------
# Human approvals
# ---------------------------------------------------------------------------

def approvals_path() -> Path:
    return RUNTIME_DIR / "human_approvals.json"


def save_approval_local(approval_record: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        rows = _read_json(approvals_path(), [])
        rows = [r for r in rows if r.get("approval_id") != approval_record.get("approval_id")]
        rows.insert(0, approval_record)
        _atomic_write_json(approvals_path(), rows[:200])
        return approval_record


def get_approval_local(approval_id: str) -> dict[str, Any] | None:
    with _LOCK:
        rows = _read_json(approvals_path(), [])
        for row in rows:
            if row.get("approval_id") == approval_id:
                return row
        return None


def get_approval_by_run_local(run_id: str) -> dict[str, Any] | None:
    with _LOCK:
        rows = _read_json(approvals_path(), [])
        for row in rows:
            if row.get("run_id") == run_id:
                return row
        return None


def list_approvals_local(limit: int = 50) -> list[dict[str, Any]]:
    with _LOCK:
        rows = _read_json(approvals_path(), [])
        return rows[:limit]


# ---------------------------------------------------------------------------
# USGS / Synchronization status
# ---------------------------------------------------------------------------

def sync_status_path() -> Path:
    return RUNTIME_DIR / "sync_status.json"


def save_sync_status_local(status_record: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        rows = _read_json(sync_status_path(), [])
        rows.insert(0, status_record)
        _atomic_write_json(sync_status_path(), rows[:100])
        return status_record


def get_latest_sync_status_local(source_name: str = "USGS") -> dict[str, Any] | None:
    with _LOCK:
        rows = _read_json(sync_status_path(), [])
        for row in rows:
            if row.get("source_name") == source_name:
                return row
        return None


def list_sync_history_local(limit: int = 20) -> list[dict[str, Any]]:
    with _LOCK:
        rows = _read_json(sync_status_path(), [])
        return rows[:limit]

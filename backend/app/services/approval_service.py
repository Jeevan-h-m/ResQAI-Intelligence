"""Human approval workflow and audit-trail persistence for ResQAI."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import mysql.connector

from backend.app.config import get_settings
from backend.app.services.runtime_store import (
    get_approval_by_run_local,
    get_approval_local,
    list_approvals_local,
    save_approval_local,
)
from database.repositories import save_approval_db


class ApprovalTransitionError(ValueError):
    """Raised when an invalid approval state transition is attempted."""


class ApprovalNotFoundError(KeyError):
    """Raised when an approval record cannot be found."""


def _persist_approval(record: dict[str, Any]) -> None:
    save_approval_local(record)
    settings = get_settings()
    if settings.app_mode != "offline_demo":
        try:
            save_approval_db(record)
        except mysql.connector.Error:
            pass


def create_proposal(run_id: str, event_id: str) -> dict[str, Any]:
    """Create a new 'proposed' approval record for a completed agent run."""
    existing = get_approval_by_run_local(run_id)
    if existing is not None:
        return existing

    record = {
        "approval_id": f"APR-{uuid.uuid4().hex[:10].upper()}",
        "run_id": run_id,
        "event_id": event_id,
        "status": "proposed",
        "operator_id": None,
        "operator_auth_mode": get_settings().auth_mode,
        "comments": None,
        "proposed_at": datetime.now(timezone.utc).isoformat(),
        "decided_at": None,
    }
    _persist_approval(record)
    return record


def decide_approval(
    approval_id: str,
    decision: str,
    operator_id: str | None = None,
    comments: str | None = None,
    provided_token: str | None = None,
) -> dict[str, Any]:
    """Transition a 'proposed' recommendation to 'approved' or 'rejected'."""
    if decision not in {"approved", "rejected"}:
        raise ApprovalTransitionError("Decision must be 'approved' or 'rejected'.")

    settings = get_settings()
    if settings.auth_mode == "token":
        if not provided_token or provided_token != settings.operator_token:
            raise PermissionError("Valid operator token is required in token auth mode.")

    record = get_approval_local(approval_id)
    if record is None:
        raise ApprovalNotFoundError(f"Approval record {approval_id} not found.")

    if record["status"] != "proposed":
        raise ApprovalTransitionError(
            f"Approval {approval_id} is already '{record['status']}' and cannot transition to '{decision}'."
        )

    effective_operator = (operator_id or "").strip() or settings.default_operator
    record = {
        **record,
        "status": decision,
        "operator_id": effective_operator,
        "operator_auth_mode": settings.auth_mode,
        "comments": (comments or "").strip() or None,
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }
    _persist_approval(record)
    return record


def get_approval(approval_id: str) -> dict[str, Any] | None:
    return get_approval_local(approval_id)


def get_approval_for_run(run_id: str) -> dict[str, Any] | None:
    return get_approval_by_run_local(run_id)


def list_approval_history(limit: int = 50) -> list[dict[str, Any]]:
    return list_approvals_local(limit=limit)

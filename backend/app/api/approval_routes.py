"""Human approval and audit-trail FastAPI routes."""
from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from backend.app.services.approval_service import (
    ApprovalNotFoundError,
    ApprovalTransitionError,
    decide_approval,
    get_approval,
    list_approval_history,
)

router = APIRouter(
    prefix="/api/v1/approvals",
    tags=["Human Approval"],
)


class ApprovalDecisionRequest(BaseModel):
    operator_id: str | None = None
    comments: str | None = None


@router.get("")
def list_approvals(limit: int = 50):
    """List human approval audit records."""
    rows = list_approval_history(limit=limit)
    return {"count": len(rows), "approvals": rows}


@router.get("/{approval_id}")
def get_approval_detail(approval_id: str):
    """Get a single human approval record."""
    record = get_approval(approval_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Approval {approval_id} not found.")
    return record


@router.post("/{approval_id}/approve")
def approve_recommendation(
    approval_id: str,
    payload: ApprovalDecisionRequest | None = None,
    x_operator_token: str | None = Header(default=None),
):
    """Approve a proposed agent recommendation."""
    req = payload or ApprovalDecisionRequest()
    try:
        return decide_approval(
            approval_id=approval_id,
            decision="approved",
            operator_id=req.operator_id,
            comments=req.comments,
            provided_token=x_operator_token,
        )
    except ApprovalNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ApprovalTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.post("/{approval_id}/reject")
def reject_recommendation(
    approval_id: str,
    payload: ApprovalDecisionRequest | None = None,
    x_operator_token: str | None = Header(default=None),
):
    """Reject a proposed agent recommendation."""
    req = payload or ApprovalDecisionRequest()
    try:
        return decide_approval(
            approval_id=approval_id,
            decision="rejected",
            operator_id=req.operator_id,
            comments=req.comments,
            provided_token=x_operator_token,
        )
    except ApprovalNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ApprovalTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

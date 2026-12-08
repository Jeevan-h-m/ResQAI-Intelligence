"""Agentic AI execution and run-history FastAPI routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.services.agent_service import (
    get_agent_run,
    list_agent_runs,
    run_agent_workflow,
)
from backend.app.services.approval_service import get_approval_for_run

router = APIRouter(
    prefix="/api/v1/agent",
    tags=["Agentic AI"],
)


class AgentRunRequest(BaseModel):
    event_id: str | None = None
    use_osm: bool = False
    simulate_closure_segment_id: str | None = None
    simulate_road_id: str | None = None
    scenario_payload: dict[str, Any] | None = None


@router.post("/run")
def execute_agent_run(request: AgentRunRequest | None = None):
    """Execute the tool-calling agent workflow and create a pending human approval."""
    req = request or AgentRunRequest()
    result = run_agent_workflow(
        event_id=req.event_id,
        use_osm=req.use_osm,
        simulate_closure_segment_id=req.simulate_closure_segment_id,
        simulate_road_id=req.simulate_road_id,
        scenario_payload=req.scenario_payload,
    )
    if result["status"] == "failed":
        raise HTTPException(
            status_code=500,
            detail={
                "run_id": result["run_id"],
                "message": "Agent workflow failed. Review server logs for details.",
            },
        )
    return result


@router.get("/runs")
def get_agent_runs(limit: int = 50):
    """List persisted agent run records."""
    runs = list_agent_runs(limit=limit)
    return {"count": len(runs), "runs": runs}


@router.get("/runs/{run_id}")
def get_agent_run_detail(run_id: str):
    """Return a single agent run and its associated human approval status."""
    run = get_agent_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Agent run {run_id} not found.")
    approval = get_approval_for_run(run_id)
    return {**run, "approval": approval}

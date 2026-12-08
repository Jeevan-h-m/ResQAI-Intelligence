"""Tool-calling Agentic AI decision-support orchestrator for ResQAI.

Follows: Observe -> Assess -> Identify affected zones -> Retrieve resources ->
Request routes -> Run optimizer -> Evaluate allocation -> Explain recommendation ->
Wait for human approval.

All routes and numerical allocations come strictly from the existing GIS planner
and OR-Tools allocator; the agent never invents routes or quantities.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
import mysql.connector

from backend.app.agents.disaster_agent import build_integrated_assessment
from backend.app.config import get_settings
from backend.app.integrations.routing_client import create_osm_plan, create_simulated_plan
from backend.app.services.approval_service import create_proposal
from backend.app.services.earthquake_service import get_earthquakes_from_database
from backend.app.services.runtime_store import (
    get_agent_run_local,
    list_agent_runs_local,
    save_agent_run_local,
)
from database.repositories import save_agent_run_db
from digital_twin.builder import build_twin_state
from digital_twin.osm_closures import load_osm_closures, set_osm_segment_blocked
from digital_twin.updater import ensure_state_initialized, update_road_status

logger = logging.getLogger(__name__)


def _persist_run(run_record: dict[str, Any]) -> None:
    save_agent_run_local(run_record)
    settings = get_settings()
    if settings.app_mode != "offline_demo":
        try:
            save_agent_run_db(run_record)
        except mysql.connector.Error:
            pass


def _tool_get_digital_twin_state() -> dict[str, Any]:
    return build_twin_state()


def _tool_get_disaster_event(event_id: str | None = None, twin_state: dict[str, Any] | None = None) -> dict[str, Any]:
    state = twin_state or build_twin_state()
    events = state.get("disaster_events", [])
    if event_id:
        for ev in events:
            if ev.get("event_id") == event_id:
                return ev
        for eq in get_earthquakes_from_database():
            if eq.source_event_id == event_id:
                return eq.model_dump(mode="json")
        raise ValueError(f"Disaster event {event_id} not found.")
    if events:
        return max(events, key=lambda e: float(e.get("magnitude") or 0.0))
    db_events = get_earthquakes_from_database(limit=10)
    if db_events:
        return db_events[0].model_dump(mode="json")
    raise ValueError("No disaster events available in Digital Twin or database.")


def _tool_compare_plans(baseline: dict[str, Any], updated: dict[str, Any]) -> dict[str, Any]:
    base_alloc = baseline.get("allocation", {})
    new_alloc = updated.get("allocation", {})
    return {
        "baseline_status": base_alloc.get("status"),
        "updated_status": new_alloc.get("status"),
        "baseline_allocated_total": base_alloc.get("total_allocated", 0),
        "updated_allocated_total": new_alloc.get("total_allocated", 0),
        "baseline_unmet_demand": base_alloc.get("total_unmet_demand", 0),
        "updated_unmet_demand": new_alloc.get("total_unmet_demand", 0),
        "baseline_travel_cost": base_alloc.get("total_travel_cost"),
        "updated_travel_cost": new_alloc.get("total_travel_cost"),
    }


def _generate_llm_summary(summary_context: dict[str, Any]) -> tuple[str | None, str | None]:
    """Optional LLM narrative generation using verified tool outputs only."""
    settings = get_settings()
    if settings.agent_mode == "deterministic":
        return None, None

    prompt = (
        "You are the ResQAI disaster decision-support coordinator. "
        "Summarize ONLY the verified GIS/OR-Tools tool outputs below in 3-4 concise sentences "
        "for a human commander awaiting approval. Do not invent numbers, routes, or quantities.\n\n"
        + json.dumps(summary_context, default=str)
    )

    try:
        if settings.agent_mode == "openai":
            resp = httpx.post(
                f"{settings.openai_base_url}/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": settings.openai_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                },
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip(), None

        if settings.agent_mode == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            resp = httpx.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text, None
    except Exception:
        return None, "LLM provider unavailable; used deterministic explanation."

    return None, None


def run_agent_workflow(
    event_id: str | None = None,
    use_osm: bool = False,
    simulate_closure_segment_id: str | None = None,
    simulate_road_id: str | None = None,
    scenario_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute the full tool-calling agentic decision-support workflow."""
    settings = get_settings()
    run_id = f"RUN-{uuid.uuid4().hex[:10].upper()}"
    created_at = datetime.now(timezone.utc).isoformat()

    tool_calls: list[dict[str, Any]] = []
    tool_results: list[dict[str, Any]] = []
    errors: list[str] = []

    def _record_step(tool_name: str, args: dict[str, Any], result: Any = None, error: str | None = None) -> None:
        tool_calls.append({"tool": tool_name, "arguments": args, "timestamp": datetime.now(timezone.utc).isoformat()})
        tool_results.append({"tool": tool_name, "ok": error is None, "output": result, "error": error})
        if error:
            errors.append(f"{tool_name}: {error}")

    input_state = {
        "event_id": event_id,
        "use_osm": use_osm,
        "simulate_closure_segment_id": simulate_closure_segment_id,
        "simulate_road_id": simulate_road_id,
    }

    try:
        # 1. Observe Digital Twin state
        twin_state = _tool_get_digital_twin_state()
        _record_step(
            "get_digital_twin_state",
            {},
            {
                "twin_id": twin_state["metadata"]["twin_id"],
                "data_mode": twin_state["metadata"]["data_mode"],
                "locations_count": len(twin_state["locations"]),
                "resources_count": len(twin_state["resources"]),
            },
        )

        # 2. Retrieve disaster event
        event = _tool_get_disaster_event(event_id=event_id, twin_state=twin_state)
        resolved_event_id = str(event.get("event_id") or event.get("source_event_id") or "UNKNOWN")
        _record_step("get_disaster_event", {"event_id": event_id}, event)

        # 3 & 4 & 5. Run disaster assessment + identify affected zones + retrieve resources
        if scenario_payload is None:
            if event.get("magnitude") is None:
                raise ValueError(
                    f"Disaster event {resolved_event_id} is missing magnitude; "
                    "cannot run assessment without an explicit magnitude."
                )
            drill = {
                "latitude": event["latitude"],
                "longitude": event["longitude"],
                "magnitude": float(event["magnitude"]),
            }
        else:
            drill = None
        assessment = build_integrated_assessment(
            event_id=resolved_event_id,
            drill=drill,
            scenario=scenario_payload,
            twin_state=twin_state,
        ).model_dump()
        _record_step("run_disaster_assessment", {"event_id": resolved_event_id}, {
            "severity": assessment["severity"],
            "impact_radius_km": assessment["impact_radius_km"],
            "assessment": assessment["explanation"]["assessment"],
        })
        _record_step("get_affected_zones", {"event_id": resolved_event_id}, assessment["affected_zones"])
        _record_step("get_available_resources", {}, assessment["available_inventory"])

        # 6 & 7. Generate GIS routes & run OR-Tools resource allocation
        planner_payload = scenario_payload or {
            "road_network": twin_state["road_network"],
            "locations": twin_state["locations"],
            "resources": twin_state["resources"],
            "resource_requirements": twin_state["resource_requirements"],
        }
        if use_osm:
            baseline_plan = create_osm_plan(planner_payload)
        else:
            baseline_plan = create_simulated_plan(planner_payload)

        _record_step("generate_gis_routes", {"use_osm": use_osm}, {
            "routing_metric": baseline_plan.get("routing_metric"),
            "routes_checked": baseline_plan.get("routes_checked", {}),
        })
        _record_step("run_resource_allocation", {}, baseline_plan.get("allocation", {}))

        active_plan = baseline_plan
        plan_comparison = None

        # 8, 9, 10. Optional road closure simulation & recalculation
        if simulate_closure_segment_id and use_osm:
            closure_res = set_osm_segment_blocked(simulate_closure_segment_id, True)
            _record_step("simulate_road_closure", {"segment_id": simulate_closure_segment_id}, closure_res)
            updated_plan = create_osm_plan(planner_payload)
            _record_step("recalculate_routes", {"use_osm": True}, {
                "routes_checked": updated_plan.get("routes_checked", {}),
                "allocation": updated_plan.get("allocation", {}),
            })
            plan_comparison = _tool_compare_plans(baseline_plan, updated_plan)
            _record_step("compare_response_plans", {}, plan_comparison)
            active_plan = updated_plan
        elif simulate_road_id and not use_osm:
            sim_network = json.loads(json.dumps(planner_payload["road_network"]))
            for road in sim_network.get("roads", []):
                if road["road_id"] == simulate_road_id:
                    road["status"] = "blocked"
            _record_step("simulate_road_closure", {"road_id": simulate_road_id}, {"status": "blocked"})
            updated_payload = {**planner_payload, "road_network": sim_network}
            updated_plan = create_simulated_plan(updated_payload)
            _record_step("recalculate_routes", {"use_osm": False}, {
                "routes_checked": updated_plan.get("routes_checked", {}),
                "allocation": updated_plan.get("allocation", {}),
            })
            plan_comparison = _tool_compare_plans(baseline_plan, updated_plan)
            _record_step("compare_response_plans", {}, plan_comparison)
            active_plan = updated_plan

        # 11. Generate recommendation
        alloc = active_plan.get("allocation", {})
        assignments = alloc.get("allocations", [])
        unmet_list = alloc.get("unmet_demands", [])
        total_allocated = sum(int(item.get("allocated_quantity", 0)) for item in assignments)
        total_unmet = sum(int(item.get("unmet_quantity", 0)) for item in unmet_list)
        deterministic_summary = (
            f"Event {resolved_event_id} (M{event.get('magnitude')}, severity={assessment['severity']}): "
            f"GIS routing + OR-Tools optimizer status='{alloc.get('status')}', "
            f"assignments={len(assignments)}, total_allocated={total_allocated}, "
            f"unmet_demand={total_unmet}. Awaiting human commander approval before any dispatch."
        )
        llm_narrative, llm_warning = _generate_llm_summary({
            "event_id": resolved_event_id,
            "severity": assessment["severity"],
            "allocation": alloc,
            "plan_comparison": plan_comparison,
        })
        if llm_warning:
            errors.append(llm_warning)

        recommendation = {
            "summary": llm_narrative or deterministic_summary,
            "deterministic_summary": deterministic_summary,
            "severity": assessment["severity"],
            "allocation": alloc,
            "routes_checked": active_plan.get("routes_checked", {}),
            "plan_comparison": plan_comparison,
            "requires_human_approval": True,
            "advisory_only": True,
        }
        _record_step("generate_recommendation", {}, recommendation)

        run_record = {
            "run_id": run_id,
            "event_id": resolved_event_id,
            "agent_mode": settings.agent_mode,
            "status": "completed",
            "input_state": input_state,
            "tool_calls": tool_calls,
            "tool_results": tool_results,
            "recommendation": recommendation,
            "errors": errors,
            "created_at": created_at,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        _persist_run(run_record)
        approval = create_proposal(run_id=run_id, event_id=resolved_event_id)
        return {**run_record, "approval": approval}

    except Exception as exc:
        logger.error(
            "Agent workflow failed run_id=%s error_type=%s",
            run_id,
            type(exc).__name__,
        )
        errors.append("An internal error occurred while running the agent workflow.")
        failed_record = {
            "run_id": run_id,
            "event_id": event_id or "UNKNOWN",
            "agent_mode": settings.agent_mode,
            "status": "failed",
            "input_state": input_state,
            "tool_calls": tool_calls,
            "tool_results": tool_results,
            "recommendation": None,
            "errors": errors,
            "created_at": created_at,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        _persist_run(failed_record)
        return failed_record


def get_agent_run(run_id: str) -> dict[str, Any] | None:
    return get_agent_run_local(run_id)


def list_agent_runs(limit: int = 50) -> list[dict[str, Any]]:
    return list_agent_runs_local(limit=limit)

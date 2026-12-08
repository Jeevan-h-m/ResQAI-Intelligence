"""Operator-friendly summary of a GIS plan (per zone, per facility, totals)."""
from __future__ import annotations

from typing import Any


def summarize_plan(
    plan: dict[str, Any],
    locations: list[dict[str, Any]],
    demands: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate allocation results.

    ``demands`` are the canonical resource_requirements rows that were supplied
    (before any filtering), so zones skipped by the planner are still reported.
    """
    allocation = plan.get("allocation") or {}
    allocations = allocation.get("allocations") or []
    unmet = allocation.get("unmet_demands") or []
    names = {str(l["location_id"]): l.get("name") or str(l["location_id"]) for l in locations}
    routes = plan.get("routes_checked") or {}

    required: dict[str, dict[str, int]] = {}
    for d in demands:
        qty = int(d.get("required_quantity", 0))
        if qty > 0:
            z = str(d["zone_id"])
            required.setdefault(z, {})
            required[z][d["resource_type"]] = required[z].get(d["resource_type"], 0) + qty

    delivered: dict[str, dict[str, int]] = {}
    per_facility: dict[str, dict[str, int]] = {}
    for a in allocations:
        z, f, t, q = str(a["zone_id"]), str(a["from_location_id"]), a["resource_type"], int(a["quantity"])
        delivered.setdefault(z, {})
        delivered[z][t] = delivered[z].get(t, 0) + q
        per_facility.setdefault(f, {})
        per_facility[f][t] = per_facility[f].get(t, 0) + q

    zones = []
    for z, needs in required.items():
        need_total = sum(needs.values())
        got_total = sum(delivered.get(z, {}).values())
        zones.append({
            "zone_id": z,
            "name": names.get(z, z),
            "required": needs,
            "delivered": delivered.get(z, {}),
            "required_total": need_total,
            "delivered_total": got_total,
            "coverage_pct": round(100.0 * got_total / need_total, 1) if need_total else 100.0,
        })
    zones.sort(key=lambda r: (r["coverage_pct"], r["zone_id"]))

    total_need = sum(z["required_total"] for z in zones)
    total_got = sum(z["delivered_total"] for z in zones)
    worst = max((a.get("travel_cost", 0) for a in allocations), default=0)
    unit = plan.get("travel_cost_unit", "seconds")
    worst_min = round(worst / 60.0, 1) if unit == "seconds" else float(worst)

    unreachable = [k for k, r in routes.items() if isinstance(r, dict) and not r.get("found", True)]
    return {
        "routing_source": plan.get("routing_source"),
        "allocation_outcome": allocation.get("allocation_outcome") or allocation.get("status"),
        "total_required": total_need,
        "total_delivered": total_got,
        "overall_coverage_pct": round(100.0 * total_got / total_need, 1) if total_need else 100.0,
        "longest_dispatch_minutes": worst_min,
        "zones": zones,
        "facility_dispatch": [
            {"facility_id": f, "name": names.get(f, f), "dispatched": v}
            for f, v in sorted(per_facility.items())
        ],
        "unmet_demands": unmet,
        "unreachable_routes": unreachable,
    }

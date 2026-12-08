"""Priority-aware resource allocation using Google OR-Tools CP-SAT.

Input assumptions:
- resources are discrete units (e.g., kits, water containers, medical packs)
- demand rows describe a resource type needed by a zone
- travel_costs maps (resource.location_id, demand.zone_id) to a non-negative cost
The optimizer prioritizes serving higher-priority demand, then minimizes travel cost.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Tuple


def allocate_resources(resources: list[dict], demands: list[dict],
                       travel_costs: dict[tuple[str, str], int]) -> dict:
    # Keep solver status separate from the operational result. CP-SAT can
    # correctly report OPTIMAL when the best solution allocates zero units;
    # callers must not interpret that as a successful deployment.
    if not demands:
        return {
            "status": "not_run",
            "allocation_outcome": "no_demands",
            "message": "No positive resource demands were provided.",
            "allocations": [],
            "unmet_demands": [],
            "objective_value": 0.0,
        }

    available_resources = [
        resource for resource in resources
        if resource.get("status", "available") == "available"
        and int(resource.get("available_quantity", 0)) > 0
    ]
    if not available_resources:
        return {
            "status": "not_run",
            "allocation_outcome": "no_resources_available",
            "message": "No available resource units were supplied to the optimizer.",
            "allocations": [],
            "unmet_demands": [
                {
                    "demand_id": demand["demand_id"],
                    "zone_id": demand["zone_id"],
                    "resource_type": demand["resource_type"],
                    "unmet_quantity": int(demand["required_quantity"]),
                    "priority": int(demand.get("priority", 1)),
                    "reason": "no_available_resources",
                }
                for demand in demands
                if int(demand["required_quantity"]) > 0
            ],
            "objective_value": 0.0,
        }

    has_eligible_pair = any(
        resource["resource_type"] == demand["resource_type"]
        and (resource["location_id"], demand["zone_id"]) in travel_costs
        for resource in available_resources
        for demand in demands
    )
    if not has_eligible_pair:
        return {
            "status": "not_run",
            "allocation_outcome": "no_eligible_routes",
            "message": "No compatible resource-to-demand route was available for allocation.",
            "allocations": [],
            "unmet_demands": [
                {
                    "demand_id": demand["demand_id"],
                    "zone_id": demand["zone_id"],
                    "resource_type": demand["resource_type"],
                    "unmet_quantity": int(demand["required_quantity"]),
                    "priority": int(demand.get("priority", 1)),
                    "reason": "no_available_resources",
                }
                for demand in demands
                if int(demand["required_quantity"]) > 0
            ],
            "objective_value": 0.0,
        }

    try:
        from ortools.sat.python import cp_model
    except ImportError as exc:
        raise ImportError(
            "OR-Tools is required for resource optimization. Install requirements.txt."
        ) from exc

    model = cp_model.CpModel()
    eligible = []
    total_possible_cost = 0

    for ri, resource in enumerate(resources):

        # Only allocate resources that are currently available.
        if resource.get("status", "available") != "available":
            continue

        for di, demand in enumerate(demands):
            if resource["resource_type"] != demand["resource_type"]:
                continue

            key = (resource["location_id"], demand["zone_id"])

            if key not in travel_costs:
                continue

            cost = int(travel_costs[key])

            if cost < 0:
                raise ValueError("travel costs must be non-negative")

            eligible.append((ri, di, cost))

            total_possible_cost += cost * min(
                int(resource["available_quantity"]),
                int(demand["required_quantity"])
            )
    # A reward larger than every possible aggregate travel cost gives lexicographic
    # behavior: priority-weighted fulfillment first, travel cost second.
    reward_unit = total_possible_cost + 1
    x = {}
    for ri, di, cost in eligible:
        max_qty = min(
            int(resources[ri]["available_quantity"]),
            int(demands[di]["required_quantity"])
        )
        x[(ri, di)] = model.NewIntVar(0, max_qty, f"x_r{ri}_d{di}")

    unmet = {}
    for di, demand in enumerate(demands):
        required = int(demand["required_quantity"])
        if required < 0:
            raise ValueError("required_quantity must be non-negative")
        unmet[di] = model.NewIntVar(0, required, f"unmet_d{di}")
        vars_for_demand = [var for (ri, d), var in x.items() if d == di]
        model.Add(sum(vars_for_demand) + unmet[di] == required)

    for ri, resource in enumerate(resources):
        available = int(resource["available_quantity"])
        if available < 0:
            raise ValueError("available_quantity must be non-negative")
        vars_for_resource = [var for (r, di), var in x.items() if r == ri]
        model.Add(sum(vars_for_resource) <= available)

    objective_terms = []
    for (ri, di), var in x.items():
        cost = next(cost for r, d, cost in eligible if r == ri and d == di)
        objective_terms.append(cost * var)
    for di, demand in enumerate(demands):
        priority = int(demand.get("priority", 1))
        if priority < 1:
            raise ValueError("priority must be >= 1")
        objective_terms.append(-priority * reward_unit * (int(demand["required_quantity"]) - unmet[di]))
    if not eligible:
        return {
            "status": "not_run",
            "allocation_outcome": "no_eligible_routes",
            "message": "No compatible resource-to-demand route was available for allocation.",
            "allocations": [],
            "unmet_demands": [
                {
                    "demand_id": demand["demand_id"],
                    "zone_id": demand["zone_id"],
                    "resource_type": demand["resource_type"],
                    "unmet_quantity": int(demand["required_quantity"]),
                    "priority": int(demand.get("priority", 1)),
                    "reason": "no_available_resources",
                }
                for demand in demands
                if int(demand["required_quantity"]) > 0
            ],
            "objective_value": 0.0,
        }

    model.Minimize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"status": "no_solution", "allocations": [], "unmet_demands": demands}

    allocations = []
    fulfilled = {di: 0 for di in range(len(demands))}
    for (ri, di), var in x.items():
        quantity = solver.Value(var)
        if quantity > 0:
            fulfilled[di] += quantity
            allocations.append({
                "resource_id": resources[ri]["resource_id"],
                "resource_type": resources[ri]["resource_type"],
                "from_location_id": resources[ri]["location_id"],
                "zone_id": demands[di]["zone_id"],
                "quantity": quantity,
                "travel_cost": next(cost for r, d, cost in eligible if r == ri and d == di),
            })

    unmet_rows = []
    for di, demand in enumerate(demands):
        remaining = int(demand["required_quantity"]) - fulfilled[di]
        if remaining > 0:
            has_route = any(
                resource["resource_type"] == demand["resource_type"]
                and (resource["location_id"], demand["zone_id"]) in travel_costs
                for resource in available_resources
            )
            unmet_rows.append({
                "demand_id": demand["demand_id"],
                "zone_id": demand["zone_id"],
                "resource_type": demand["resource_type"],
                "unmet_quantity": remaining,
                "priority": int(demand.get("priority", 1)),
                "reason": (
                    "insufficient_available_inventory"
                    if has_route
                    else "no_feasible_route_or_compatible_resource"
                ),
            })

    if not unmet_rows:
        outcome = "fully_allocated"
        message = "All demand quantities were allocated."
    elif allocations:
        outcome = "partially_allocated"
        message = "Some demand was allocated; the remaining quantities are unmet."
    else:
        outcome = "no_allocations_possible"
        message = "The optimizer found no allocation; all demand remains unmet."

    return {
        # This is the mathematical solver status, not a deployment success flag.
        "status": "optimal" if status == cp_model.OPTIMAL else "feasible",
        "allocation_outcome": outcome,
        "message": message,
        "allocations": allocations,
        "unmet_demands": unmet_rows,
        "objective_value": solver.ObjectiveValue(),
    }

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
            unmet_rows.append({
                "demand_id": demand["demand_id"],
                "zone_id": demand["zone_id"],
                "resource_type": demand["resource_type"],
                "unmet_quantity": remaining,
                "priority": int(demand.get("priority", 1)),
            })

    return {
        "status": "optimal" if status == cp_model.OPTIMAL else "feasible",
        "allocations": allocations,
        "unmet_demands": unmet_rows,
        "objective_value": solver.ObjectiveValue(),
    }

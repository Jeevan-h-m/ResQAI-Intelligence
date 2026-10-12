"""Connect ResQAI simulated datasets, A* routing, and OR-Tools allocation."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from gis.data_loader import (
    load_locations, load_resource_requirements, load_resources, load_road_network,
)
from gis.routing.routing_service import RoutingService
from gis.optimization.allocator import allocate_resources


def build_response_plan(data_dir: str | Path = "data/simulated") -> dict[str, Any]:
    data_dir = Path(data_dir)
    network = load_road_network(data_dir / "road_network.json")
    locations = load_locations(data_dir / "locations.json")
    raw_resources = load_resources(data_dir / "resources.json")
    raw_demands = load_resource_requirements(data_dir / "resource_requirements.json")

    locations_by_id = {row["location_id"]: row for row in locations}
    router = RoutingService(network)

    # Only operational locations and currently available resources participate.
    usable_resources = []
    for row in raw_resources:
        location = locations_by_id.get(row.get("location_id"))
        if row.get("status") != "available" or not location:
            continue
        if location.get("status") != "operational" or int(row.get("available_quantity", 0)) <= 0:
            continue
        usable_resources.append({
            "resource_id": row["resource_id"],
            "resource_type": row["resource_type"],
            "location_id": row["location_id"],
            "available_quantity": int(row["available_quantity"]),
        })

    demands = []
    for row in raw_demands:
        zone = locations_by_id.get(row.get("zone_id"))
        if not zone or zone.get("status") != "operational":
            continue
        demands.append({
            "demand_id": row["requirement_id"],
            "zone_id": row["zone_id"],
            "resource_type": row["resource_type"],
            "required_quantity": int(row["required_quantity"]),
            "priority": int(row.get("priority", 1)),
        })

    # Allocator accepts integer costs. Round travel time to the nearest minute.
    # Missing keys mean no valid route, so unreachable destinations are ineligible.
    travel_costs: dict[tuple[str, str], int] = {}
    route_details: dict[str, dict[str, Any]] = {}
    for resource in usable_resources:
        source = locations_by_id[resource["location_id"]]
        for demand in demands:
            target = locations_by_id[demand["zone_id"]]
            if resource["resource_type"] != demand["resource_type"]:
                continue
            route = router.get_route(source["node_id"], target["node_id"], "travel_time_min")
            route_details[f'{resource["location_id"]}->{demand["zone_id"]}'] = route
            if route["found"]:
                travel_costs[(resource["location_id"], demand["zone_id"])] = round(
                    float(route["total_cost"])
                )

    allocation = allocate_resources(usable_resources, demands, travel_costs)
    return {
        "routing_metric": "travel_time_min",
        "routes_checked": route_details,
        "allocation": allocation,
        "notes": [
            "This is a simulated decision-support result; a human authority must approve deployments.",
            "Destinations without a valid route are excluded from allocation eligibility.",
            "Travel costs are rounded to whole minutes for the integer optimizer.",
        ],
    }


if __name__ == "__main__":
    import json
    print(json.dumps(build_response_plan(), indent=2))

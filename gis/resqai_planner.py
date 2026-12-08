"""Connect ResQAI datasets, OSM road routing, and resource optimization."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from gis.data_loader import (
    load_locations,
    load_resource_requirements,
    load_resources,
    load_road_network,
)
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.integrations.osm_loader import load_osm_road_network
from gis.integrations.osm_closures import (
    apply_osm_closures as _apply_osm_closures,
    route_segment_details as _route_segment_details,
)
from gis.integrations.location_mapper import map_locations_to_osm_nodes
from gis.routing.service import RoutingService
from gis.optimization.service import allocate_resources


def _filter_resources_and_demands(
    locations: list[dict[str, Any]],
    raw_resources: list[dict[str, Any]],
    raw_demands: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Keep only resources and demand zones at operational locations."""
    locations_by_id = {
        str(row["location_id"]): row
        for row in locations
    }

    usable_resources = []
    for row in raw_resources:
        location_id = str(row.get("location_id", ""))
        location = locations_by_id.get(location_id)

        if row.get("status") != "available" or location is None:
            continue
        if location.get("status") != "operational":
            continue

        quantity = int(row.get("available_quantity", 0))
        if quantity <= 0:
            continue

        usable_resources.append({
            "resource_id": str(row["resource_id"]),
            "resource_type": str(row["resource_type"]),
            "location_id": location_id,
            "available_quantity": quantity,
        })

    demands = []
    for row in raw_demands:
        zone_id = str(row.get("zone_id", ""))
        zone = locations_by_id.get(zone_id)

        if zone is None or zone.get("status") != "operational":
            continue

        required_quantity = int(row.get("required_quantity", 0))
        if required_quantity <= 0:
            continue

        demands.append({
            "demand_id": str(row["requirement_id"]),
            "zone_id": zone_id,
            "resource_type": str(row["resource_type"]),
            "required_quantity": required_quantity,
            "priority": int(row.get("priority", 1)),
        })

    return usable_resources, demands


def _get_osm_route_geometry(
    path: list[str],
    edge_indices: list[int],
    network: RoadNetwork,
) -> list[dict[str, float]]:
    """Build an ordered Leaflet-ready coordinate list from OSM edge geometry.

    RoadEdge.geometry is expected to contain (latitude, longitude) tuples.
    If an edge has no stored geometry, its endpoint coordinates are used.
    """
    if not path:
        return []

    if len(path) == 1:
        node = network.nodes[path[0]]
        return [{
            "latitude": float(node.latitude),
            "longitude": float(node.longitude),
        }]

    coordinates: list[dict[str, float]] = []

    if len(edge_indices) != len(path) - 1:
        raise ValueError(
            "A* route must contain exactly one selected edge index per path segment"
        )

    for segment_index, (from_node, to_node) in enumerate(zip(path, path[1:])):
        edge_index = edge_indices[segment_index]
        if edge_index < 0 or edge_index >= len(network.edges):
            raise ValueError(f"Invalid selected edge index: {edge_index}")

        edge = network.edges[edge_index]
        if edge.blocked:
            raise ValueError(f"Selected route edge {edge_index} is blocked")

        if edge.from_node == from_node and edge.to_node == to_node:
            reverse = False
        elif (
            edge.from_node == to_node
            and edge.to_node == from_node
            and (network.bidirectional if edge.is_bidirectional is None else edge.is_bidirectional)
        ):
            reverse = True
        else:
            raise ValueError(
                f"Selected edge {edge_index} does not connect "
                f"{from_node} -> {to_node}"
            )

        segment = list(edge.geometry or ())
        if reverse:
            segment.reverse()

        if not segment:
            start = network.nodes[from_node]
            end = network.nodes[to_node]
            segment = [
                (float(start.latitude), float(start.longitude)),
                (float(end.latitude), float(end.longitude)),
            ]

        for latitude, longitude in segment:
            point = {
                "latitude": float(latitude),
                "longitude": float(longitude),
            }
            if not coordinates or coordinates[-1] != point:
                coordinates.append(point)

    return coordinates



def build_response_plan(
    data_dir: str | Path = "data/simulated",
    unified_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a response plan using the supplied/simulated road network."""
    if unified_payload is None:
        data_dir = Path(data_dir)
        network = load_road_network(data_dir / "road_network.json")
        locations = load_locations(data_dir / "locations.json")
        raw_resources = load_resources(data_dir / "resources.json")
        raw_demands = load_resource_requirements(
            data_dir / "resource_requirements.json"
        )
    else:
        if not isinstance(unified_payload, dict):
            raise ValueError("Payload must be a JSON object")

        road_data = unified_payload.get("road_network")
        locations = unified_payload.get("locations")
        raw_resources = unified_payload.get("resources")
        raw_demands = unified_payload.get("resource_requirements")

        if not isinstance(road_data, dict):
            raise ValueError("'road_network' must be an object")
        nodes = road_data.get("nodes")
        roads = road_data.get("roads")

        if not isinstance(nodes, list) or not isinstance(roads, list):
            raise ValueError(
                "'road_network' must contain 'nodes' and 'roads' lists"
            )
        if not isinstance(locations, list):
            raise ValueError("'locations' must be a list")
        if not isinstance(raw_resources, list):
            raise ValueError("'resources' must be a list")
        if not isinstance(raw_demands, list):
            raise ValueError("'resource_requirements' must be a list")

        network = RoadNetwork()

        for row in nodes:
            network.add_node(
                RoadNode(
                    node_id=str(row["node_id"]),
                    latitude=float(row["latitude"]),
                    longitude=float(row["longitude"]),
                )
            )

        for row in roads:
            status = str(row.get("status", "open")).lower()
            if status not in {"open", "blocked"}:
                raise ValueError(f"Unknown road status: {status}")

            network.add_edge(
                RoadEdge(
                    from_node=str(row["from_node"]),
                    to_node=str(row["to_node"]),
                    distance_km=float(row["distance_km"]),
                    travel_time_min=float(row["travel_time_min"]),
                    blocked=status == "blocked",
                    road_id=str(row["road_id"]),
                    is_bidirectional=bool(
                        row.get("is_bidirectional", True)
                    ),
                )
            )

    if not locations:
        raise ValueError("At least one location is required")

    locations_by_id = {
        str(row["location_id"]): row
        for row in locations
    }
    usable_resources, demands = _filter_resources_and_demands(
        locations,
        raw_resources,
        raw_demands,
    )

    router = RoutingService(network)
    travel_costs: dict[tuple[str, str], int] = {}
    route_details: dict[str, dict[str, Any]] = {}

    for resource in usable_resources:
        source = locations_by_id[resource["location_id"]]

        for demand in demands:
            if resource["resource_type"] != demand["resource_type"]:
                continue

            target = locations_by_id[demand["zone_id"]]
            route_key = (
                f'{resource["location_id"]}->{demand["zone_id"]}'
            )

            if route_key not in route_details:
                route = router.get_route(
                    source["node_id"],
                    target["node_id"],
                    "travel_time_min",
                )
                route_details[route_key] = route

            route = route_details[route_key]
            if route["found"]:
                travel_costs[
                    (resource["location_id"], demand["zone_id"])
                ] = round(float(route["total_cost"]))

    allocation = allocate_resources(
        usable_resources,
        demands,
        travel_costs,
    )

    return {
        "routing_source": "simulated_road_network",
        "routing_metric": "travel_time_min",
        "travel_cost_unit": "minutes",
        "routes_checked": route_details,
        "allocation": allocation,
        "notes": [
            "This plan uses the supplied simulated road network.",
            "Blocked roads are excluded by the routing service.",
            "Destinations without a valid route are excluded from allocation eligibility.",
            "Travel costs are rounded to whole minutes for the integer optimizer.",
            "A human authority must approve emergency deployments.",
        ],
    }


def build_osm_response_plan(
    data_dir: str | Path = "data/simulated",
    radius_m: int = 1500,
    fallback_speed_kmh: float = 30.0,
    cache_dir: str | None = "data/osm_cache",
    max_snap_distance_m: float | None = None,
    mark_unreachable_out_of_range: bool = False,
    unified_payload: dict[str, Any] | None = None,
    network_override: RoadNetwork | None = None,
    routing_source_label: str | None = None,
) -> dict[str, Any]:
    """Build a response plan using OpenStreetMap roads, A*, and OR-Tools.

    ``network_override`` lets callers supply a pre-built network (for example
    the straight-line estimate used when OSM is unreachable). When given, no
    OSM download or OSM closure application happens.
    """
    data_dir = Path(data_dir)

    # 1. Load location, resource, and demand data.
    if unified_payload is not None:
        if not isinstance(unified_payload, dict):
            raise ValueError("Payload must be a JSON object")

        locations = unified_payload.get("locations")
        raw_resources = unified_payload.get("resources")
        raw_demands = unified_payload.get("resource_requirements")

        if not isinstance(locations, list):
            raise ValueError("'locations' must be a list")
        if not isinstance(raw_resources, list):
            raise ValueError("'resources' must be a list")
        if not isinstance(raw_demands, list):
            raise ValueError("'resource_requirements' must be a list")
    else:
        locations = load_locations(data_dir / "locations.json")
        raw_resources = load_resources(data_dir / "resources.json")
        raw_demands = load_resource_requirements(
            data_dir / "resource_requirements.json"
        )

    if not locations:
        raise ValueError("At least one location is required")

    # 2. Calculate the centre of the locations for the OSM download.
    latitude = sum(
        float(location["latitude"]) for location in locations
    ) / len(locations)
    longitude = sum(
        float(location["longitude"]) for location in locations
    ) / len(locations)

    # 3. Load the OSM road network (or use the supplied override).
    if network_override is not None:
        network = network_override
    else:
        network = load_osm_road_network(
            latitude=latitude,
            longitude=longitude,
            radius_m=radius_m,
            fallback_speed_kmh=fallback_speed_kmh,
            cache_dir=cache_dir,
        )

    if not network.nodes:
        raise ValueError("OSM returned an empty road network")

    # 4. Apply road closures recorded by the Digital Twin before routing.
    closure_state = (
        unified_payload.get("osm_road_closures")
        if unified_payload is not None
        else None
    )
    if network_override is not None:
        applied_closures, skipped_closures = [], []
    else:
        applied_closures, skipped_closures = _apply_osm_closures(
            network,
            closure_state,
        )

    # 5. Snap each location to its nearest OSM road-network node.
    mapped_locations = map_locations_to_osm_nodes(
        locations=locations,
        network=network,
        max_snap_distance_m=max_snap_distance_m,
        mark_out_of_range=mark_unreachable_out_of_range,
    )
    locations_by_id = {
        str(location["location_id"]): location
        for location in mapped_locations
    }

    # 5. Keep only operational resources and demand zones.
    usable_resources, demands = _filter_resources_and_demands(
        mapped_locations,
        raw_resources,
        raw_demands,
    )

    # 6. Calculate routes and attach road geometry.
    router = RoutingService(network)
    travel_costs: dict[tuple[str, str], int] = {}
    route_details: dict[str, dict[str, Any]] = {}

    for resource in usable_resources:
        source = locations_by_id[resource["location_id"]]

        for demand in demands:
            if resource["resource_type"] != demand["resource_type"]:
                continue

            target = locations_by_id[demand["zone_id"]]
            route_key = (
                f'{resource["location_id"]}->{demand["zone_id"]}'
            )

            if route_key not in route_details:
                if (
                    not source.get("osm_reachable", True)
                    or not target.get("osm_reachable", True)
                    or source.get("node_id") is None
                    or target.get("node_id") is None
                ):
                    reason = (
                        source.get("reachability_reason")
                        or target.get("reachability_reason")
                        or "Location is outside the downloaded OSM road network."
                    )
                    route = {
                        "found": False,
                        "path": [],
                        "total_cost": None,
                        "metric": "travel_time_min",
                        "message": f"Unreachable: {reason}",
                        "coordinates": [],
                        "road_segments": [],
                        "travel_time_seconds": None,
                    }
                else:
                    route = router.get_route(
                        source["node_id"],
                        target["node_id"],
                        "travel_time_min",
                    )

                    route["coordinates"] = (
                        _get_osm_route_geometry(
                            route["path"], route.get("edge_indices", []), network
                        )
                        if route["found"]
                        else []
                    )
                    route["road_segments"] = (
                        _route_segment_details(
                            route["path"], route.get("edge_indices", []), network
                        )
                        if route["found"]
                        else []
                    )
                    route["travel_time_seconds"] = (
                        round(float(route["total_cost"]) * 60)
                        if route["found"]
                        else None
                    )
                route_details[route_key] = route

            route = route_details[route_key]
            if route["found"]:
                travel_costs[
                    (resource["location_id"], demand["zone_id"])
                ] = int(route["travel_time_seconds"])

    # 7. Optimize resource allocation.
    allocation = allocate_resources(
        usable_resources,
        demands,
        travel_costs,
    )

    # 8. Return the complete response.
    return {
        "routing_source": routing_source_label or "OpenStreetMap",
        "routing_metric": "travel_time_min",
        "travel_cost_unit": "seconds",
        "network": {
            "node_count": len(network.nodes),
            "edge_count": len(network.edges),
            "center": {
                "latitude": latitude,
                "longitude": longitude,
            },
            "radius_m": radius_m,
        },
        "mapped_locations": mapped_locations,
        "out_of_network_locations": [
            loc["location_id"]
            for loc in mapped_locations
            if not loc.get("osm_reachable", True)
        ],

        # Closures successfully applied to the current OSM graph.
        "blocked_osm_segments": applied_closures,

        # Stale or unknown segment IDs that were not applied.
        "skipped_osm_segments": skipped_closures,

        "routes_checked": route_details,
        "allocation": allocation,
        "notes": ([
            "Road network is an ESTIMATE: straight-line distance x detour factor at a fixed speed.",
            "No real road geometry or road closures were used; treat travel times as rough planning figures.",
        ] if network_override is not None else [
            "Road network data is obtained from OpenStreetMap.",
            "Digital Twin OSM segment closures are excluded from A* routing.",
            "OSM segment IDs identify a physical way segment by OSM way and endpoint pair.",
            "Location snapping uses straight-line distance to the nearest OSM node.",
        ]) + [
            "Travel times are estimates, not live traffic information.",
            "Destinations without a valid route are excluded from allocation eligibility.",
            "Travel costs are converted into integer seconds for optimization.",
            "A human authority must approve all emergency deployments.",
        ],
    }


if __name__ == "__main__":
    import json

    print(json.dumps(build_response_plan(), indent=2))

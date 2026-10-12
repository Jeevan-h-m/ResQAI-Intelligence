# ResQAI GIS Routing

## Purpose
Compute a minimum-cost route over a road graph for disaster response. The implementation supports distance- or travel-time-based costs, blocked edges, and geographic A* heuristics.

## Files
- `graph.py`: validated node/road data model and adjacency generation
- `astar.py`: A* search, Haversine distance, route result
- `routing_service.py`: stable backend-facing interface
- `demo.py`: sample network demonstration

## Run demo
From repository root:
```bash
python -m gis.routing.demo
```

## Cost model and heuristic
- `distance_km`: edge weights are kilometres; straight-line distance is used as a lower-bound heuristic.
- `travel_time_min`: edge weights are minutes; straight-line distance divided by `max_speed_kmh` is used as a lower-bound heuristic. The configured maximum speed must be at least as high as any possible network speed. If that cannot be guaranteed, use a zero heuristic (Dijkstra behavior) until a safe bound is established.

The sample data is illustrative, not a verified road network.

## Blocked roads
Mark edges with `blocked=True`, or call `network.set_road_blocked("ROAD_ID", True)`. In a bidirectional network, the road is excluded in both directions.

## Backend integration contract
```python
result = routing_service.get_route(
    start_node="station_1",
    goal_node="zone_1",
    optimize_by="travel_time_min",
)
```
Returns a JSON-serializable dictionary with `found`, `path`, `total_cost`, `metric`, and `message`.

## Next integration requirements
Agree node IDs, road IDs, coordinates, road directionality, cost units, blocked-road updates, and data refresh strategy with the data/backend owners before replacing sample data.

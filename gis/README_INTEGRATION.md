# ResQAI dataset integration patch

## Files
- `gis/routing/graph.py`: preserves compatibility with the current graph while respecting each road's `is_bidirectional` value.
- `gis/data_loader.py`: reads Manoj's four JSON dataset formats (helpers for all four files).
- `gis/resqai_planner.py`: connects data loading, A* routing, and OR-Tools allocation.
- `tests/test_dataset_integration.py`: tests against the actual `data/simulated` JSON files.

## Apply
Extract this ZIP at the repository root and allow the `gis/routing/graph.py` file to replace the existing file. Keep the other existing routing and allocator files.

Run from repository root:
```powershell
python -m unittest discover -s tests -v
python -m gis.resqai_planner
```

## Expected behavior with the current simulated dataset
- NODE001 to NODE003 uses ROAD003 with a travel time of 9 minutes.
- NODE001 to NODE004 is unreachable because ROAD004 is blocked and no alternative connection exists.
- Three ambulances cannot satisfy both zones' total demand of four. The reachable priority-5 zone receives priority, while the unreachable zone is reported as unmet.

This is a simulated decision-support prototype, not a real emergency dispatch system. Human authorities must review all results.


---

## Public GIS Service Interfaces

The GIS module exposes stable public interfaces for backend integration.

### 1. Routing Service

**Import:**

```python
from gis.routing.service import RoutingService
```

**Usage:**

```python
routing_service = RoutingService(network)

route = routing_service.get_route(
    start_node,
    goal_node,
    optimize_by="travel_time_min"
)
```

Supported optimization metrics:
- `travel_time_min`
- `distance_km`

The method returns a dictionary containing the route result.

### 2. Optimization Service

**Import:**

```python
from gis.optimization.service import allocate_resources
```

**Usage:**

```python
result = allocate_resources(
    resources,
    demands,
    travel_costs
)
```

Travel costs must be non-negative integers. In the OSM integration, costs are represented in seconds.

### 3. Integration Rules

- Backend should import GIS functionality through the public service modules.
- Routing algorithms and optimization implementation remain internal to GIS.
- GIS modules must not depend on FastAPI.
- Backend should communicate with GIS through its integration clients.

# ResQAI Resource Optimization

## Purpose
Allocate limited resources to disaster-affected zones, respecting resource type and supply constraints, prioritizing higher-priority demand, and considering travel cost.

## Current implementation
`allocator.py` uses Google OR-Tools CP-SAT. Resource quantities are discrete integers. It is a starter optimization model and not yet a complete emergency logistics model.

## Inputs
Resources:
```python
{"resource_id": "R1", "resource_type": "water", "location_id": "station_1", "available_quantity": 50}
```
Demands:
```python
{"demand_id": "D1", "zone_id": "zone_1", "resource_type": "water", "required_quantity": 30, "priority": 5}
```
Travel costs:
```python
{("station_1", "zone_1"): 12}
```
Travel cost units must be consistent (e.g. minutes).

## Install
From repository root:
```bash
python -m pip install -r requirements.txt
```

## Limitations to resolve before production
- Agree exact data contracts with Manoj and Lankesh.
- Define priority policy with project mentor/team.
- Include vehicle capacity, multiple trips, route feasibility, expiry, and delivery time windows only if required by the approved scope.
- Validate against representative scenarios and compare baseline heuristics.

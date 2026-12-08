ResQAI Pearsall, Texas - Synthetic GIS Test Dataset
=====================================================

USGS event context (real source record):
- Event ID: tx2026waxmhq
- Magnitude: 2.8
- Reported place: 15 km E of Pearsall, Texas
- Epicenter: 28.876, -98.938
- Event time: 2026-11-09 02:28:10 UTC
- Source: https://earthquake.usgs.gov/earthquakes/eventpage/tx2026waxmhq

IMPORTANT:
The USGS event metadata above is real and was supplied for this test. All nearby facilities,
resource inventories, affected-zone demands, and road-network nodes/edges in this package are
synthetic and illustrative. They are NOT verified emergency services, actual inventory, official
damage estimates, or an actual road graph. The synthetic road edges are not OSM geometry and
must not be used to claim real-road route accuracy.

Files:
- event_context.json: selected USGS event context.
- road_network.json: illustrative graph for testing graph routing, feasibility, blocked edges,
  alternative paths, and travel-time cost.
- locations.json: synthetic facilities and affected zones.
- resources.json: synthetic resource quantities and availability.
- resource_requirements.json: synthetic demand and priority.

For real OSM routing tests:
Use the event coordinates and synthetic facility/zone coordinates as inputs to your existing
OSM planner, which should obtain its road graph from OSM. Do not load this synthetic
road_network.json as though it were OSM.

Recommended checks:
1. Confirm every resource.location_id exists in locations.json.
2. Confirm every requirement.zone_id exists in locations.json.
3. Confirm every road endpoint exists in road_network.json nodes.
4. Run normal route/allocation tests, then mark one road status as "blocked" and verify
   that routing uses an alternative path or reports unreachable.

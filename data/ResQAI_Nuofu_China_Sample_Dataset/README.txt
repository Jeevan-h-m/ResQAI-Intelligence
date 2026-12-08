ResQAI Nuofu, China sample GIS dataset
==========================================

USGS event: us6000u321
Epicenter: 21.9272, 99.1332
Magnitude: 4.4
Place: 66 km WSW of Nuofu, China

IMPORTANT:
All facilities, resources, affected zones and demand quantities in this package are
SYNTHETIC test data. They are not verified real-world emergency infrastructure
or inventory. Facility names are prefixed with SIM.

Files:
- event_context.json
- locations.json
- resources.json
- resource_requirements.json

No road_network.json is included. Use ResQAI's OSM mode to retrieve actual mapped
road geometry for this region. OSM roads are not proof that any facility or
emergency resource exists.

Test suggestions:
1. Load this dataset in a separate dataset folder first.
2. Verify the selected event ID and epicenter are us6000u321 / 21.9272, 99.1332.
3. Run OSM routing and check whether the returned graph covers all four zones.
4. Run resource allocation. Demand intentionally exceeds some resource totals so
   the output should show both allocations and unmet demand.
5. For blocked-road testing, block an actual returned OSM segment using the
   application's closure mechanism; do not use synthetic road IDs with OSM mode.

If your current UI reads only data/simulated, back up the existing files before
temporarily replacing them. Restore the original dataset after testing.

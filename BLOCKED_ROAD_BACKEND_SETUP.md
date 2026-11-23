# ResQAI — Digital Twin / OSM blocked-road backend integration

## What changed

- OSM road IDs now identify one physical segment using its OSM way ID and canonical endpoint pair. The same ID is used for both directions of that segment.
- `POST /api/v1/digital-twin/roads/block` and `/unblock` persist the selected OSM segment IDs in `data/simulated/osm_road_closures.json`.
- `GET /api/v1/digital-twin/state` includes the persisted `osm_road_closures` object.
- `POST /api/v1/gis/osm-plan` applies those closures to the downloaded OSM graph before A* routing.
- Each route now includes `road_segments`, with the stable `segment_id` values the frontend can use for controls.

## API usage

Use a `segment_id` returned in `routes_checked[...].road_segments`. Do not use simulated IDs such as `ROAD001`.

Block one segment:

```http
POST /api/v1/digital-twin/roads/block
Content-Type: application/json

{
  "segment_id": "osm:12345:100:200"
}
```

Unblock it:

```http
POST /api/v1/digital-twin/roads/unblock
Content-Type: application/json

{
  "segment_id": "osm:12345:100:200"
}
```

After blocking/unblocking, fetch `/api/v1/digital-twin/state` again and submit that complete state as the body to `POST /api/v1/gis/osm-plan`. The returned route should avoid blocked segments. The response's `blocked_osm_segments` lists the closures applied to that OSM graph.

## Important behavior

- Closures are persisted locally in `data/simulated/osm_road_closures.json`; they survive backend restarts on that machine.
- A stale segment ID that no longer exists in the downloaded OSM graph causes the OSM plan request to return a validation error. Refresh the plan and choose a current segment.
- This is a prototype simulation control, not an authenticated emergency-authority workflow. Add authentication/authorization before production use.
- OSM travel times remain estimates, not live traffic.

## Dependencies

`requirements.txt` now includes `osmnx>=2.0,<3`. Install the repository dependencies in the project's virtual environment before running the full OSM/API tests.

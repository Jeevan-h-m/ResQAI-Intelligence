# ResQAI: AI-Driven Disaster Response and Resource Intelligence

ResQAI is an academic disaster-response decision-support platform that combines geospatial intelligence (A* routing over OpenStreetMap and simulated road networks), OR-Tools CP-SAT resource optimization, a validated Digital Twin, USGS seismic ingestion, and a tool-calling Agentic AI workflow gated by human approval.

> **Decision-Support Only:** ResQAI never autonomously deploys real emergency resources. Every AI recommendation enters a `proposed` state and requires explicit human operator approval or rejection.

---

## Architecture Overview

```text
Disaster Data (USGS / Simulated Drill)
  → Ingestion & Validation (backend/app/services/earthquake_service.py)
  → Persistence (MySQL via database/repositories.py OR atomic offline JSON via runtime_store.py)
  → Digital Twin (digital_twin/builder.py, updater.py, validator.py, osm_closures.py)
  → Integrated Disaster Assessment (backend/app/agents/disaster_agent.py + gis/scenario_builder.py)
  → GIS Routing & OR-Tools Optimization (gis/resqai_planner.py, gis/routing/, gis/optimization/)
  → Tool-Calling Agentic AI (backend/app/services/agent_service.py)
  → Human Approval & Audit Gate (backend/app/services/approval_service.py)
  → FastAPI REST APIs (backend/app/main.py)
  → Leaflet + Dashboard Frontend (Frontend/)
```

---

## Prerequisites & Setup

- **Python:** 3.11+
- **Dependencies:** Install via:
  ```bash
  pip install -r requirements.txt
  ```
- **Environment Configuration:** Copy `.env.example` to `.env` and adjust settings:
  ```bash
  cp .env.example .env
  ```
  Key variables:
  - `RESQAI_APP_MODE`: `auto` (default), `offline_demo` (uses clearly labelled simulated drill fixtures), or `database` (requires MySQL).
  - `RESQAI_DB_HOST`, `RESQAI_DB_PORT`, `RESQAI_DB_USER`, `RESQAI_DB_PASSWORD`, `RESQAI_DB_NAME`: MySQL connection settings.
  - `RESQAI_AGENT_MODE`: `deterministic` (default offline mode), `openai`, or `gemini`.
  - `RESQAI_AUTH_MODE`: `demo` (academic operator identity) or `token` (requires `RESQAI_OPERATOR_TOKEN` via `X-Operator-Token` header).

---

## Using Your Own Zone Data (Custom Zone Planner)

Open `Frontend/planner.html` (sidebar: *Custom Zone Planner*), or call the API directly.

1. `GET  /api/v1/gis/plan-generic/sample` - an editable example of the input format.
2. `POST /api/v1/gis/plan-generic/validate` - checks your data and returns **all** errors and warnings
   (duplicate ids, resources at unknown facilities, demand for a resource nobody stocks, shortfalls, ...).
3. `POST /api/v1/gis/plan-generic` - validates, routes, optimizes and returns the plan plus a `summary`
   (per-zone coverage, per-facility dispatch, unmet demand with reasons).

Input shape: `disaster` (id, type, lat/lon), `affected_zones[]` (id, lat/lon, priority, `resource_requirements[]`),
`facilities[]` (id, lat/lon, status, `available_resources[]`). The web page also imports CSV
(`zones.csv`: zone_id,name,latitude,longitude,priority,affected_population,resource_type,required_quantity;
`facilities.csv`: facility_id,name,facility_type,latitude,longitude,status,resource_id,resource_type,quantity).

`routing_mode`: `auto` (default - OpenStreetMap, falling back to an *estimated* straight-line network if OSM
cannot be reached via any configured Overpass mirror - typically within a few seconds), `osm` (strict), or `estimated` (never contacts OSM).
Estimated plans are labelled `estimated_straight_line` and are rough planning figures, not road-accurate routes.
Resource types and statuses are normalised (`"Water Tanker"` = `water_tanker`, `"Active"` = operational).

---

## OpenStreetMap (Overpass) Resilience Settings

The OSM loader reads the local cache first, then tries several Overpass mirrors with bounded retries.
Optional environment variables: `RESQAI_OVERPASS_URL`, `RESQAI_OVERPASS_FALLBACK_URLS` (comma-separated),
`RESQAI_OVERPASS_CONNECT_TIMEOUT` (5 s), `RESQAI_OVERPASS_READ_TIMEOUT` (15 s),
`RESQAI_OVERPASS_MAX_RETRIES` (1, max 3), `RESQAI_OVERPASS_BACKOFF_BASE` (0.5 s).
When every mirror fails, strict OSM endpoints return HTTP 503 `OSM_PROVIDER_UNAVAILABLE` (retryable).

---

## Database Setup & Seeding (MySQL Mode)

1. Ensure MySQL 8.x is running and configure credentials in `.env`.
2. Run schema migrations and seed simulated datasets:
   ```bash
   python -m database.seed
   ```
   This applies `database/schema/schema.sql` (`earthquakes`, `locations`, `resources`, `resource_requirements`, `road_closures`, `agent_runs`, `human_approvals`, `sync_status`) and loads `data/simulated/*.json`.

---

## Offline Demonstration Mode

To run without MySQL, paid LLM keys, or live network access:
```bash
set RESQAI_APP_MODE=offline_demo
set RESQAI_AGENT_MODE=deterministic
uvicorn backend.app.main:app --reload
```
In offline mode, operational updates, agent runs, human approvals, and sync status are persisted atomically to `data/runtime/`.

---

## Starting Backend & Frontend

1. **Backend (FastAPI + Swagger UI at `http://127.0.0.1:8000/docs`):**
   ```bash
   uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Frontend (static server):**
   ```bash
   python -m http.server 5500 -d Frontend
   ```
   Open `http://127.0.0.1:5500/index.html` or `http://127.0.0.1:5500/map.html`.

---

## Key API Endpoints

- `GET /api/v1/health` & `GET /api/v1/system/status` — Health & real runtime/DB/agent status
- `GET /api/v1/earthquakes`, `POST /api/v1/earthquakes/sync`, `GET /api/v1/earthquakes/sync/status` — Earthquake feed & USGS sync status
- `GET /api/v1/disaster/assessments`, `GET /api/v1/disaster/assessments/integrated`, `GET /api/v1/disaster/scenario`, `POST /api/v1/disaster/scenario/osm-plan`
- `GET /api/v1/digital-twin/state`, `GET/PATCH /api/v1/digital-twin/locations`, `GET/PATCH /api/v1/digital-twin/resources`
- `GET /api/v1/digital-twin/roads/closures`, `POST /api/v1/digital-twin/roads/block`, `POST /api/v1/digital-twin/roads/unblock`, `POST /api/v1/digital-twin/roads/simulated/block`, `POST /api/v1/digital-twin/roads/simulated/unblock`
- `GET/POST /api/v1/gis/plan`, `POST /api/v1/gis/osm-plan`, `POST /api/v1/gis/recalculate`
- `POST /api/v1/agent/run`, `GET /api/v1/agent/runs`, `GET /api/v1/agent/runs/{run_id}`
- `GET /api/v1/approvals`, `POST /api/v1/approvals/{approval_id}/approve`, `POST /api/v1/approvals/{approval_id}/reject`

---

## Running Tests

Run the offline test suite (includes unit, Digital Twin, GIS/OSM cached, optimization, API, and 16-step E2E acceptance tests):
```bash
python -m pytest -q
```
Validate the Digital Twin JSON schema:
```bash
python -m digital_twin.test_schema
```

---

## Known Limitations

- Live MySQL verification requires configuring `RESQAI_DB_PASSWORD` in `.env` for the local MySQL server.
- Offline mode persists Digital Twin overrides, agent runs, approvals, and sync status using atomic JSON files in `data/runtime/` (not SQLite).
- USGS earthquake synchronization is manual (`POST /api/v1/earthquakes/sync`); `RESQAI_AUTO_SYNC_ENABLED` is a reserved configuration flag with no active background scheduler.
- Live USGS and Overpass API calls require internet access; offline tests and `offline_demo` mode use cached/simulated drill fixtures.
- Academic demonstration authentication uses `RESQAI_AUTH_MODE=demo` by default; enable `token` mode for operator token checks.

---

## Routing Geometry Notes

- A* (`gis/routing/astar.py`) records exact `RoadNetwork.edges` indices (`edge_indices`) alongside `path` and `total_cost` so OSM geometry assembly uses the exact selected edge rather than guessing among parallel edges.
- `set_road_blocked()` preserves edge geometry when toggling blocked status. `edge_indices` are in-memory indices for the current `RoadNetwork.edges` list and should not be persisted across graph rebuilds.

---

## Packaging

- Never zip or archive `.venv/`, `venv/`, `__pycache__/`, `.pytest_cache/`, or `.env` when sharing or packaging the repository.

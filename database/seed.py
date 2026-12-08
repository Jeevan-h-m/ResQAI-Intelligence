"""Database migration and simulated seed-data loader for ResQAI."""
from __future__ import annotations

import json
from pathlib import Path

from backend.app.config import PROJECT_ROOT
from database.connection import get_connection
from database.repositories import (
    set_road_closure_db,
    upsert_locations,
    upsert_resource_requirements,
    upsert_resources,
)

SCHEMA_PATH = PROJECT_ROOT / "database" / "schema" / "schema.sql"
DATA_DIR = PROJECT_ROOT / "data" / "simulated"


def run_migrations(schema_path: Path = SCHEMA_PATH) -> None:
    """Execute DDL statements from schema.sql against configured MySQL."""
    sql = schema_path.read_text(encoding="utf-8")
    statements = [stmt.strip() for stmt in sql.split(";") if stmt.strip()]
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        for stmt in statements:
            cur.execute(stmt)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def seed_simulated_data(data_dir: Path = DATA_DIR) -> dict[str, int]:
    """Load simulated JSON datasets into MySQL tables."""
    locations = json.loads((data_dir / "locations.json").read_text(encoding="utf-8"))["locations"]
    resources = json.loads((data_dir / "resources.json").read_text(encoding="utf-8"))["resources"]
    requirements = json.loads(
        (data_dir / "resource_requirements.json").read_text(encoding="utf-8")
    )["resource_requirements"]

    closures_file = data_dir / "osm_road_closures.json"
    blocked_ids = []
    if closures_file.exists():
        blocked_ids = json.loads(closures_file.read_text(encoding="utf-8")).get("blocked_segment_ids", [])

    loc_count = upsert_locations(locations)
    res_count = upsert_resources(resources)
    req_count = upsert_resource_requirements(requirements)
    closure_count = 0
    for seg_id in blocked_ids:
        closure_count += set_road_closure_db(seg_id, True, reason="Seeded simulated closure", updated_by="seed")

    return {
        "locations_upserted": loc_count,
        "resources_upserted": res_count,
        "requirements_upserted": req_count,
        "closures_upserted": closure_count,
    }


if __name__ == "__main__":
    print("Running ResQAI MySQL migrations...")
    run_migrations()
    print("Seeding simulated datasets into MySQL...")
    summary = seed_simulated_data()
    print("Seed complete:", summary)

"""MySQL repository helpers for locations, resources, closures, agents, approvals, and sync status."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from database.connection import get_connection


def _utc_naive(dt_val: Any) -> datetime | None:
    if dt_val is None:
        return None
    if isinstance(dt_val, str):
        parsed = datetime.fromisoformat(dt_val.replace("Z", "+00:00"))
    elif isinstance(dt_val, datetime):
        parsed = dt_val
    else:
        return None
    if parsed.tzinfo is not None:
        return parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------

def upsert_locations(locations: list[dict[str, Any]]) -> int:
    if not locations:
        return 0
    query = """
        INSERT INTO locations (
            location_id, name, location_type, node_id, latitude, longitude, geo_point, status
        )
        VALUES (
            %(location_id)s, %(name)s, %(location_type)s, %(node_id)s,
            %(latitude)s, %(longitude)s, ST_GeomFromText(%(wkt)s), %(status)s
        )
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            location_type = VALUES(location_type),
            node_id = VALUES(node_id),
            latitude = VALUES(latitude),
            longitude = VALUES(longitude),
            geo_point = VALUES(geo_point),
            status = VALUES(status)
    """
    rows = []
    for loc in locations:
        lat = float(loc["latitude"])
        lon = float(loc["longitude"])
        rows.append({
            "location_id": loc["location_id"],
            "name": loc["name"],
            "location_type": loc["location_type"],
            "node_id": loc.get("node_id"),
            "latitude": lat,
            "longitude": lon,
            "wkt": f"POINT({lon} {lat})",
            "status": loc.get("status", "operational"),
        })
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.executemany(query, rows)
        conn.commit()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def get_locations() -> list[dict[str, Any]]:
    query = """
        SELECT location_id, name, location_type, node_id, latitude, longitude, status, updated_at
        FROM locations
        ORDER BY location_id
    """
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query)
        rows = cur.fetchall()
        for row in rows:
            row["latitude"] = float(row["latitude"])
            row["longitude"] = float(row["longitude"])
        return rows
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def update_location_status_db(location_id: str, status: str) -> int:
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.execute("UPDATE locations SET status = %s WHERE location_id = %s", (status, location_id))
        conn.commit()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


# ---------------------------------------------------------------------------
# Resources & Requirements
# ---------------------------------------------------------------------------

def upsert_resources(resources: list[dict[str, Any]]) -> int:
    if not resources:
        return 0
    query = """
        INSERT INTO resources (
            resource_id, resource_type, location_id, available_quantity, status, unit, quantity_source
        )
        VALUES (
            %(resource_id)s, %(resource_type)s, %(location_id)s,
            %(available_quantity)s, %(status)s, %(unit)s, %(quantity_source)s
        )
        ON DUPLICATE KEY UPDATE
            resource_type = VALUES(resource_type),
            location_id = VALUES(location_id),
            available_quantity = VALUES(available_quantity),
            status = VALUES(status),
            unit = VALUES(unit),
            quantity_source = VALUES(quantity_source)
    """
    rows = [{
        "resource_id": r["resource_id"],
        "resource_type": r["resource_type"],
        "location_id": r["location_id"],
        "available_quantity": int(r["available_quantity"]),
        "status": r.get("status", "available"),
        "unit": r["unit"],
        "quantity_source": r.get("quantity_source"),
    } for r in resources]
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.executemany(query, rows)
        conn.commit()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def get_resources() -> list[dict[str, Any]]:
    query = """
        SELECT resource_id, resource_type, location_id, available_quantity, status, unit, quantity_source, updated_at
        FROM resources
        ORDER BY resource_id
    """
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query)
        return cur.fetchall()
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def update_resource_quantity_db(resource_id: str, new_quantity: int, status: str) -> int:
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE resources SET available_quantity = %s, status = %s WHERE resource_id = %s",
            (new_quantity, status, resource_id),
        )
        conn.commit()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def upsert_resource_requirements(requirements: list[dict[str, Any]]) -> int:
    if not requirements:
        return 0
    query = """
        INSERT INTO resource_requirements (
            requirement_id, zone_id, resource_type, required_quantity, priority, quantity_source
        )
        VALUES (
            %(requirement_id)s, %(zone_id)s, %(resource_type)s,
            %(required_quantity)s, %(priority)s, %(quantity_source)s
        )
        ON DUPLICATE KEY UPDATE
            zone_id = VALUES(zone_id),
            resource_type = VALUES(resource_type),
            required_quantity = VALUES(required_quantity),
            priority = VALUES(priority),
            quantity_source = VALUES(quantity_source)
    """
    rows = [{
        "requirement_id": r["requirement_id"],
        "zone_id": r["zone_id"],
        "resource_type": r["resource_type"],
        "required_quantity": int(r["required_quantity"]),
        "priority": int(r["priority"]),
        "quantity_source": r.get("quantity_source"),
    } for r in requirements]
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.executemany(query, rows)
        conn.commit()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def get_resource_requirements() -> list[dict[str, Any]]:
    query = """
        SELECT requirement_id, zone_id, resource_type, required_quantity, priority, quantity_source, updated_at
        FROM resource_requirements
        ORDER BY priority DESC, requirement_id
    """
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query)
        return cur.fetchall()
    finally:
        if cur is not None:
            cur.close()
        conn.close()


# ---------------------------------------------------------------------------
# Road Closures
# ---------------------------------------------------------------------------

def set_road_closure_db(segment_id: str, blocked: bool, reason: str | None = None, updated_by: str | None = None) -> int:
    status = "blocked" if blocked else "open"
    query = """
        INSERT INTO road_closures (segment_id, status, reason, updated_by)
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            status = VALUES(status),
            reason = VALUES(reason),
            updated_by = VALUES(updated_by)
    """
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.execute(query, (segment_id, status, reason, updated_by))
        conn.commit()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def get_blocked_closures_db() -> list[str]:
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.execute("SELECT segment_id FROM road_closures WHERE status = 'blocked' ORDER BY segment_id")
        return [row[0] for row in cur.fetchall()]
    finally:
        if cur is not None:
            cur.close()
        conn.close()


# ---------------------------------------------------------------------------
# Agent Runs & Human Approvals
# ---------------------------------------------------------------------------

def save_agent_run_db(run_record: dict[str, Any]) -> None:
    query = """
        INSERT INTO agent_runs (
            run_id, event_id, agent_mode, status, input_state,
            tool_calls, tool_results, recommendation, errors, created_at, completed_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            status = VALUES(status),
            tool_calls = VALUES(tool_calls),
            tool_results = VALUES(tool_results),
            recommendation = VALUES(recommendation),
            errors = VALUES(errors),
            completed_at = VALUES(completed_at)
    """
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            query,
            (
                run_record["run_id"],
                run_record["event_id"],
                run_record["agent_mode"],
                run_record["status"],
                json.dumps(run_record.get("input_state", {}), default=str),
                json.dumps(run_record.get("tool_calls", []), default=str),
                json.dumps(run_record.get("tool_results", []), default=str),
                json.dumps(run_record.get("recommendation"), default=str) if run_record.get("recommendation") is not None else None,
                json.dumps(run_record.get("errors", []), default=str),
                _utc_naive(run_record["created_at"]),
                _utc_naive(run_record.get("completed_at")),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def save_approval_db(approval_record: dict[str, Any]) -> None:
    query = """
        INSERT INTO human_approvals (
            approval_id, run_id, event_id, status, operator_id, comments, proposed_at, decided_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            status = VALUES(status),
            operator_id = VALUES(operator_id),
            comments = VALUES(comments),
            decided_at = VALUES(decided_at)
    """
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            query,
            (
                approval_record["approval_id"],
                approval_record["run_id"],
                approval_record["event_id"],
                approval_record["status"],
                approval_record.get("operator_id"),
                approval_record.get("comments"),
                _utc_naive(approval_record["proposed_at"]),
                _utc_naive(approval_record.get("decided_at")),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def save_sync_status_db(status_record: dict[str, Any]) -> None:
    query = """
        INSERT INTO sync_status (
            sync_id, source_name, status, records_processed, records_upserted, error_message, synced_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """
    conn = get_connection()
    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            query,
            (
                status_record["sync_id"],
                status_record["source_name"],
                status_record["status"],
                int(status_record.get("records_processed", 0)),
                int(status_record.get("records_upserted", 0)),
                status_record.get("error_message"),
                _utc_naive(status_record["synced_at"]),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        conn.close()

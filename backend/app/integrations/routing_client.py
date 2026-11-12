"""Backend adapter for ResQAI GIS response planning."""

from typing import Any

from gis.resqai_planner import (
    build_response_plan,
    build_osm_response_plan,
)


def create_simulated_plan(
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return build_response_plan(unified_payload=payload)


def create_osm_plan(
    payload: dict[str, Any],
) -> dict[str, Any]:
    return build_osm_response_plan(unified_payload=payload)
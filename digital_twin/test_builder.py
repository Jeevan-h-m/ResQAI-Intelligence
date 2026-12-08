import mysql.connector

from backend.app.config import clear_settings_cache
from digital_twin import builder


def test_build_twin_state_when_mysql_unavailable(monkeypatch):
    """Digital Twin should initialize even when MySQL is unavailable."""

    def simulate_mysql_failure():
        raise mysql.connector.Error("Simulated MySQL connection failure")

    # Force app_mode="auto" so the test is deterministic even if RESQAI_APP_MODE=offline_demo.
    monkeypatch.setenv("RESQAI_APP_MODE", "auto")
    clear_settings_cache()

    # Simulate a database failure without connecting to MySQL.
    monkeypatch.setattr(
        builder,
        "load_earthquake_events",
        simulate_mysql_failure
    )

    try:
        state = builder.build_twin_state()
    finally:
        clear_settings_cache()

    # Digital Twin must initialize successfully.
    assert state is not None
    assert state["metadata"]["twin_id"] == "RESQAI-TWIN-001"

    # Earthquake events should fall back to an empty list.
    assert state["disaster_events"] == []

    # A warning should explain the missing earthquake data.
    assert any(
        "Earthquake events are temporarily unavailable"
        in warning
        for warning in state["warnings"]
    )

    # Other simulated datasets must remain available.
    assert isinstance(state["road_network"], dict)
    assert isinstance(state["locations"], list)
    assert isinstance(state["resources"], list)
    assert isinstance(state["resource_requirements"], list)
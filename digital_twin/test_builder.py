import mysql.connector

from digital_twin import builder


def test_build_twin_state_when_mysql_unavailable(monkeypatch):
    """Digital Twin should initialize even when MySQL is unavailable."""

    def simulate_mysql_failure():
        raise mysql.connector.Error("Simulated MySQL connection failure")

    # Simulate a database failure without connecting to MySQL.
    monkeypatch.setattr(
        builder,
        "load_earthquake_events",
        simulate_mysql_failure
    )

    state = builder.build_twin_state()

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
"""Tests for environment configuration, offline demo mode, and USGS sync tracking."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.config import ConfigurationError, clear_settings_cache, load_settings
from backend.app.main import app
from backend.app.services import earthquake_service, runtime_store


def test_config_validation_rejects_invalid_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("RESQAI_APP_MODE", "invalid_mode")
    with pytest.raises(ConfigurationError, match="RESQAI_APP_MODE"):
        load_settings(env_path=tmp_path / ".env")


def test_config_validation_requires_openai_key(tmp_path, monkeypatch):
    monkeypatch.setenv("RESQAI_APP_MODE", "offline_demo")
    monkeypatch.setenv("RESQAI_AGENT_MODE", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        load_settings(env_path=tmp_path / ".env")


def test_offline_demo_earthquakes_and_system_status(tmp_path, monkeypatch):
    monkeypatch.setenv("RESQAI_APP_MODE", "offline_demo")
    clear_settings_cache()
    try:
        client = TestClient(app)
        status_resp = client.get("/api/v1/system/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["effective_mode"] == "offline_demo"

        eq_resp = client.get("/api/v1/earthquakes")
        assert eq_resp.status_code == 200
        body = eq_resp.json()
        assert body["count"] >= 1
        assert all(item["data_source"] == "SIMULATED_DRILL" for item in body["earthquakes"])
    finally:
        clear_settings_cache()


def test_usgs_sync_records_disabled_status_in_offline_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_store, "RUNTIME_DIR", tmp_path)
    monkeypatch.setenv("RESQAI_APP_MODE", "offline_demo")
    clear_settings_cache()
    try:
        client = TestClient(app)
        sync_resp = client.post("/api/v1/earthquakes/sync")
        assert sync_resp.status_code == 503

        status_resp = client.get("/api/v1/earthquakes/sync/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["latest"]["status"] == "disabled"
    finally:
        clear_settings_cache()

"""Global pytest fixtures to keep runtime persistence isolated from workspace data/runtime/."""
from __future__ import annotations

import pytest

from backend.app.services import runtime_store


@pytest.fixture(autouse=True)
def isolate_runtime_store(tmp_path, monkeypatch):
    """Redirect runtime_store.RUNTIME_DIR to a temporary directory for every test."""
    monkeypatch.setattr(runtime_store, "RUNTIME_DIR", tmp_path / "runtime")

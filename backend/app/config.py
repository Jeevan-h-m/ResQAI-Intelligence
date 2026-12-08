"""Centralized environment-based configuration for ResQAI."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_ENV_PATH = PROJECT_ROOT / ".env"

VALID_APP_MODES = {"auto", "offline_demo", "database"}
VALID_DB_BACKENDS = {"auto", "mysql", "sqlite"}
VALID_AGENT_MODES = {"deterministic", "openai", "gemini"}
VALID_AUTH_MODES = {"demo", "token"}


class ConfigurationError(ValueError):
    """Raised when ResQAI environment configuration is invalid or incomplete."""


def _load_dotenv_file(env_path: Path) -> None:
    """Populate os.environ from a .env file without overriding existing variables."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _parse_bool(raw: str | None, default: bool, name: str) -> bool:
    if raw is None or raw.strip() == "":
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ConfigurationError(f"{name} must be a boolean ('true' or 'false'), got {raw!r}.")


def _parse_int(raw: str | None, default: int, name: str, minimum: int, maximum: int) -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer, got {raw!r}.") from exc
    if not (minimum <= value <= maximum):
        raise ConfigurationError(f"{name} must be between {minimum} and {maximum}, got {value}.")
    return value


def _parse_float(raw: str | None, default: float, name: str, minimum: float, maximum: float) -> float:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a number, got {raw!r}.") from exc
    if not (minimum <= value <= maximum):
        raise ConfigurationError(f"{name} must be between {minimum} and {maximum}, got {value}.")
    return value


@dataclass(frozen=True)
class ResQAISettings:
    """Validated runtime settings for ResQAI."""

    app_mode: str
    db_backend: str
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    sqlite_path: Path
    agent_mode: str
    openai_api_key: str
    openai_model: str
    openai_base_url: str
    gemini_api_key: str
    gemini_model: str
    min_demand_magnitude: float
    high_priority_magnitude: float
    moderate_priority_magnitude: float
    facility_search_radius_m: int
    usgs_feed_url: str
    usgs_timeout_sec: float
    auto_sync_enabled: bool
    auto_sync_interval_sec: int
    auth_mode: str
    operator_token: str
    default_operator: str
    cors_origins: tuple[str, ...]

    def validate(self) -> None:
        if self.app_mode not in VALID_APP_MODES:
            raise ConfigurationError(
                f"RESQAI_APP_MODE must be one of {sorted(VALID_APP_MODES)}, got {self.app_mode!r}."
            )
        if self.db_backend not in VALID_DB_BACKENDS:
            raise ConfigurationError(
                f"RESQAI_DB_BACKEND must be one of {sorted(VALID_DB_BACKENDS)}, got {self.db_backend!r}."
            )
        if self.agent_mode not in VALID_AGENT_MODES:
            raise ConfigurationError(
                f"RESQAI_AGENT_MODE must be one of {sorted(VALID_AGENT_MODES)}, got {self.agent_mode!r}."
            )
        if self.auth_mode not in VALID_AUTH_MODES:
            raise ConfigurationError(
                f"RESQAI_AUTH_MODE must be one of {sorted(VALID_AUTH_MODES)}, got {self.auth_mode!r}."
            )
        if self.moderate_priority_magnitude >= self.high_priority_magnitude:
            raise ConfigurationError(
                "RESQAI_MODERATE_PRIORITY_MAGNITUDE must be less than RESQAI_HIGH_PRIORITY_MAGNITUDE."
            )
        if self.agent_mode == "openai" and not self.openai_api_key:
            raise ConfigurationError(
                "RESQAI_AGENT_MODE='openai' requires OPENAI_API_KEY to be configured."
            )
        if self.agent_mode == "gemini" and not self.gemini_api_key:
            raise ConfigurationError(
                "RESQAI_AGENT_MODE='gemini' requires GEMINI_API_KEY to be configured."
            )
        if self.auth_mode == "token" and not self.operator_token:
            raise ConfigurationError(
                "RESQAI_AUTH_MODE='token' requires RESQAI_OPERATOR_TOKEN to be configured."
            )
        if self.app_mode == "database" and self.db_backend == "mysql" and not self.db_host:
            raise ConfigurationError("RESQAI_DB_HOST must not be empty in database mode.")


def load_settings(env_path: Path | None = DEFAULT_ENV_PATH) -> ResQAISettings:
    """Load and validate ResQAI settings from environment variables."""
    if env_path is not None:
        _load_dotenv_file(env_path)

    cors_raw = os.getenv(
        "RESQAI_CORS_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500,"
        "http://127.0.0.1:5501,http://localhost:5501,"
        "http://127.0.0.1:3000,http://localhost:3000,"
        "http://127.0.0.1:8000,http://localhost:8000",
    )
    cors_origins = tuple(origin.strip() for origin in cors_raw.split(",") if origin.strip())

    sqlite_raw = os.getenv("RESQAI_SQLITE_PATH", "data/runtime/resqai_offline.db").strip()
    sqlite_path = Path(sqlite_raw)
    if not sqlite_path.is_absolute():
        sqlite_path = PROJECT_ROOT / sqlite_path

    settings = ResQAISettings(
        app_mode=os.getenv("RESQAI_APP_MODE", "auto").strip().lower(),
        db_backend=os.getenv("RESQAI_DB_BACKEND", "auto").strip().lower(),
        db_host=os.getenv("RESQAI_DB_HOST", "localhost").strip(),
        db_port=_parse_int(os.getenv("RESQAI_DB_PORT"), 3306, "RESQAI_DB_PORT", 1, 65535),
        db_user=os.getenv("RESQAI_DB_USER", "root").strip(),
        db_password=os.getenv("RESQAI_DB_PASSWORD", ""),
        db_name=os.getenv("RESQAI_DB_NAME", "resqai").strip(),
        sqlite_path=sqlite_path,
        agent_mode=os.getenv("RESQAI_AGENT_MODE", "deterministic").strip().lower(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("RESQAI_OPENAI_MODEL", "gpt-4o-mini").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("RESQAI_GEMINI_MODEL", "gemini-2.5-flash").strip(),
        min_demand_magnitude=_parse_float(
            os.getenv("RESQAI_MIN_DEMAND_MAGNITUDE"), 5.0, "RESQAI_MIN_DEMAND_MAGNITUDE", 0.0, 10.0
        ),
        high_priority_magnitude=_parse_float(
            os.getenv("RESQAI_HIGH_PRIORITY_MAGNITUDE"), 7.0, "RESQAI_HIGH_PRIORITY_MAGNITUDE", 0.0, 10.0
        ),
        moderate_priority_magnitude=_parse_float(
            os.getenv("RESQAI_MODERATE_PRIORITY_MAGNITUDE"), 5.0, "RESQAI_MODERATE_PRIORITY_MAGNITUDE", 0.0, 10.0
        ),
        facility_search_radius_m=_parse_int(
            os.getenv("RESQAI_FACILITY_SEARCH_RADIUS_M"), 10000, "RESQAI_FACILITY_SEARCH_RADIUS_M", 1000, 15000
        ),
        usgs_feed_url=os.getenv(
            "RESQAI_USGS_URL",
            "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson",
        ).strip(),
        usgs_timeout_sec=_parse_float(
            os.getenv("RESQAI_USGS_TIMEOUT_SEC"), 20.0, "RESQAI_USGS_TIMEOUT_SEC", 1.0, 120.0
        ),
        auto_sync_enabled=_parse_bool(os.getenv("RESQAI_AUTO_SYNC_ENABLED"), False, "RESQAI_AUTO_SYNC_ENABLED"),
        auto_sync_interval_sec=_parse_int(
            os.getenv("RESQAI_AUTO_SYNC_INTERVAL_SEC"), 300, "RESQAI_AUTO_SYNC_INTERVAL_SEC", 30, 86400
        ),
        auth_mode=os.getenv("RESQAI_AUTH_MODE", "demo").strip().lower(),
        operator_token=os.getenv("RESQAI_OPERATOR_TOKEN", ""),
        default_operator=os.getenv("RESQAI_DEFAULT_OPERATOR", "academic-demo-commander").strip() or "academic-demo-commander",
        cors_origins=cors_origins,
    )
    settings.validate()
    return settings


@lru_cache(maxsize=1)
def get_settings() -> ResQAISettings:
    """Return cached validated application settings."""
    return load_settings()


def clear_settings_cache() -> None:
    """Reset the cached settings (useful in tests)."""
    get_settings.cache_clear()

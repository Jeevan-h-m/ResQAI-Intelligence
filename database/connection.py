import os
from mysql.connector import pooling

from backend.app.config import get_settings

_pool = None
_pool_signature = None


def reset_connection_pool() -> None:
    """Clear the cached MySQL connection pool (e.g., after env/config changes)."""
    global _pool, _pool_signature
    _pool = None
    _pool_signature = None


def get_mysql_config() -> dict:
    """Return current MySQL connection parameters from validated config/env."""
    settings = get_settings()
    return {
        "host": os.getenv("RESQAI_DB_HOST", settings.db_host),
        "port": int(os.getenv("RESQAI_DB_PORT", str(settings.db_port))),
        "user": os.getenv("RESQAI_DB_USER", settings.db_user),
        "password": os.getenv("RESQAI_DB_PASSWORD", settings.db_password),
        "database": os.getenv("RESQAI_DB_NAME", settings.db_name),
    }


def get_connection_pool():
    global _pool, _pool_signature

    cfg = get_mysql_config()
    signature = (cfg["host"], cfg["port"], cfg["user"], cfg["password"], cfg["database"])

    if _pool is None or _pool_signature != signature:
        _pool = pooling.MySQLConnectionPool(
            pool_name="resqai_pool",
            pool_size=5,
            **cfg,
        )
        _pool_signature = signature

    return _pool


def get_connection():
    return get_connection_pool().get_connection()

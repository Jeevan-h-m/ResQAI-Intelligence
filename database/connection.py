import os
import mysql.connector
from mysql.connector import pooling

_pool = None


def get_connection_pool():
    global _pool

    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="resqai_pool",
            pool_size=5,
            host=os.getenv("RESQAI_DB_HOST", "localhost"),
            port=int(os.getenv("RESQAI_DB_PORT", "3306")),
            user=os.getenv("RESQAI_DB_USER", "root"),
            password=os.getenv("RESQAI_DB_PASSWORD", ""),
            database=os.getenv("RESQAI_DB_NAME", "resqai"),
        )

    return _pool


def get_connection():
    return get_connection_pool().get_connection()
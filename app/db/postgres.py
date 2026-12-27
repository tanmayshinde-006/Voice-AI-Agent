"""PostgreSQL connection helper and schema initialization."""

from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.config import get_settings

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect() -> psycopg.Connection[dict[str, Any]]:
    """Open a Postgres connection returning dict rows with autocommit enabled."""
    return psycopg.connect(
        get_settings().database_url,
        row_factory=dict_row,
        autocommit=True,
    )


def init_db() -> None:
    """Apply schema.sql to recreate all PostgreSQL tables and indexes."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect() as conn:
        conn.execute(sql)

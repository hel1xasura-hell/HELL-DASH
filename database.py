"""
database.py
============
PostgreSQL connection management for the Guild Glory Bot.

Uses `psycopg` (psycopg3) with its built-in connection pool — no ORM.
All other modules obtain connections through `db_pool.connection()` as a
context manager, which automatically returns the connection to the pool
and commits/rolls back as appropriate.

Usage:
    from database import db_pool

    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator, Optional

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import settings

logger = logging.getLogger(__name__)


class Database:
    """
    Thin wrapper around a psycopg ConnectionPool.

    Provides a single, lazily-initialized pool for the whole application
    lifetime and helper methods for schema bootstrapping and health checks.
    """

    def __init__(self, dsn: str, min_size: int = 1, max_size: int = 10) -> None:
        self._dsn = dsn
        self._pool: Optional[ConnectionPool] = ConnectionPool(
            conninfo=dsn,
            min_size=min_size,
            max_size=max_size,
            kwargs={"row_factory": dict_row, "autocommit": False},
            open=True,
        )
        logger.info("Database connection pool initialized (min=%d, max=%d)", min_size, max_size)

    @contextmanager
    def connection(self) -> Generator[psycopg.Connection, None, None]:
        """
        Context manager that yields a pooled connection.

        Commits on successful exit, rolls back and re-raises on exception.
        """
        assert self._pool is not None, "Connection pool is not open"
        with self._pool.connection() as conn:
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def health_check(self) -> bool:
        """Run a trivial query to confirm the database is reachable."""
        try:
            with self.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error("Database health check failed: %s", exc)
            return False

    def bootstrap_schema(self, schema_path: str = "db/schema.sql") -> None:
        """
        Apply the schema file. Safe to run on every startup because the
        schema uses `CREATE TABLE IF NOT EXISTS` throughout.
        """
        with open(schema_path, "r", encoding="utf-8") as f:
            schema_sql = f.read()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(schema_sql)
        logger.info("Database schema ensured from %s", schema_path)

    def close(self) -> None:
        """Close the pool cleanly on application shutdown."""
        if self._pool is not None:
            self._pool.close()
            self._pool = None
            logger.info("Database connection pool closed")


# Singleton instance used throughout the application.
db_pool = Database(dsn=settings.DATABASE_URL)

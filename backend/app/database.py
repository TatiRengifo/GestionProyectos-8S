"""SQLAlchemy engine, session management, and non-destructive SQLite schema evolution."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

logger = logging.getLogger("backend.database")


class Base(DeclarativeBase):
    """Declarative base for Backend Core ORM models."""


def _ensure_sqlite_directory(database_url: str) -> None:
    if not database_url.startswith("sqlite:///"):
        return
    raw_path = database_url[len("sqlite:///") :]
    if not raw_path or raw_path == ":memory:" or raw_path.startswith("file:"):
        return
    path_clean = raw_path.split("?", 1)[0]
    db_file = Path(path_clean)
    db_file.parent.mkdir(parents=True, exist_ok=True)


def build_engine(database_url: str) -> Engine:
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        _ensure_sqlite_directory(database_url)
        is_memory = ":memory:" in database_url
        connect_args = {"check_same_thread": False, "timeout": 15}
        kwargs: dict = {"connect_args": connect_args}
        if is_memory:
            kwargs["poolclass"] = StaticPool
        engine = create_engine(database_url, **kwargs)

        @event.listens_for(engine, "connect")
        def _configure_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            if not is_memory:
                cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

        return engine

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )


class DatabaseManager:
    """Encapsulates engine and session factory for clean lifecycle and isolated tests."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.engine = build_engine(database_url)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    def _migrate_sqlite_legacy_schema(self) -> None:
        """Upgrade legacy Phase 1 telemetry_records (where current_a/predicted_class were NOT NULL)."""
        if not self.database_url.startswith("sqlite"):
            return
        with self.engine.begin() as conn:
            table_exists = conn.execute(
                text(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='telemetry_records';"
                )
            ).fetchone()
            if not table_exists:
                return

            cols_info = conn.execute(
                text("PRAGMA table_info(telemetry_records);")
            ).fetchall()
            col_map = {row[1]: {"notnull": int(row[3])} for row in cols_info}

            needs_rebuild = (
                col_map.get("current_a", {}).get("notnull", 0) == 1
                or col_map.get("predicted_class", {}).get("notnull", 0) == 1
                or "data_source" not in col_map
                or "vibration_std_g" not in col_map
                or "pulsos" not in col_map
            )
            if not needs_rebuild:
                return

            logger.info("Upgrading legacy SQLite telemetry_records schema for 3-sensor Phase 3...")
            conn.execute(text("ALTER TABLE telemetry_records RENAME TO _telemetry_records_legacy;"))

        from app import models  # noqa: F401

        Base.metadata.create_all(bind=self.engine)

        with self.engine.begin() as conn:
            legacy_cols = {
                row[1]
                for row in conn.execute(
                    text("PRAGMA table_info(_telemetry_records_legacy);")
                ).fetchall()
            }
            shared = [
                c
                for c in (
                    "motor_id",
                    "timestamp_iso",
                    "timestamp_epoch",
                    "date_day",
                    "sequence_id",
                    "is_buffered",
                    "operating_mode",
                    "temperature_c",
                    "vibration_mms",
                    "vibration_g",
                    "vibration_peak_g",
                    "vibration_crest_factor",
                    "vibration_kurtosis",
                    "vib_x_g",
                    "vib_y_g",
                    "vib_z_g",
                    "current_a",
                    "rpm",
                    "alert_level",
                    "led_color",
                    "buzzer_active",
                    "relay_cutoff",
                    "wifi_rssi_dbm",
                    "thresholds_version",
                    "predicted_class",
                    "predicted_label",
                    "confidence_pct",
                    "probabilities_json",
                    "health_score_pct",
                    "health_band",
                    "rul_hours_estimate",
                    "recommendation",
                    "created_at_iso",
                )
                if c in legacy_cols
            ]
            if shared:
                cols_csv = ", ".join(shared)
                conn.execute(
                    text(
                        f"INSERT INTO telemetry_records ({cols_csv}, data_source) "
                        f"SELECT {cols_csv}, 'seed' FROM _telemetry_records_legacy;"
                    )
                )
            conn.execute(text("DROP TABLE _telemetry_records_legacy;"))

    def create_tables(self) -> None:
        from app import models  # noqa: F401

        self._migrate_sqlite_legacy_schema()
        Base.metadata.create_all(bind=self.engine)

    def get_session(self) -> Generator[Session, None, None]:
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()

    def dispose(self) -> None:
        self.engine.dispose()

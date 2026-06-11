"""SQLAlchemy engine/session setup with a single DATABASE_URL abstraction.

- SQLite (default) is used for local development.
- PostgreSQL is used in production simply by setting DATABASE_URL.
"""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

settings = get_settings()

# SQLite needs check_same_thread=False when used with FastAPI's threadpool.
connect_args = (
    # timeout lets SQLite wait on the write lock instead of failing immediately,
    # which matters now that a background analysis thread writes concurrently.
    {"check_same_thread": False, "timeout": 30}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables and apply additive column migrations.

    ``create_all`` only creates missing *tables*, so a lightweight
    add-missing-columns pass keeps an existing SQLite/PostgreSQL database working
    when new model columns are introduced (no data loss, no separate migration
    tool needed for this prototype).
    """
    from . import models  # noqa: F401  (ensure models are imported)

    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


def _add_missing_columns() -> None:
    from sqlalchemy import inspect

    insp = inspect(engine)
    preparer = engine.dialect.identifier_preparer
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing:
                    continue
                col_type = col.type.compile(dialect=engine.dialect)
                table_name = preparer.quote(table.name)
                column_name = preparer.quote(col.name)
                try:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {col_type}"
                    )
                except Exception:  # pragma: no cover - best-effort additive migration
                    pass

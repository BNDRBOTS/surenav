from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True, expire_on_commit=False)


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_surveillance_site_columns() -> None:
    inspector = inspect(engine)
    if "surveillance_sites" not in inspector.get_table_names():
        return

    existing = {column["name"] for column in inspector.get_columns("surveillance_sites")}
    statements: list[str] = []

    if "verification_status" not in existing:
        statements.append("ALTER TABLE surveillance_sites ADD COLUMN verification_status VARCHAR(16) NOT NULL DEFAULT 'pending'")
    if "verification_note" not in existing:
        statements.append("ALTER TABLE surveillance_sites ADD COLUMN verification_note TEXT NOT NULL DEFAULT ''")
    if "moderated_at" not in existing:
        statements.append("ALTER TABLE surveillance_sites ADD COLUMN moderated_at DATETIME NULL")

    if statements:
        with engine.begin() as connection:
            for statement in statements:
                connection.execute(text(statement))

    refreshed = {column["name"] for column in inspect(engine).get_columns("surveillance_sites")}
    if {"verified", "verification_status"} <= refreshed:
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE surveillance_sites
                    SET verification_status = CASE
                        WHEN verified = 1 THEN 'verified'
                        WHEN verification_status IS NULL OR verification_status = '' THEN 'pending'
                        ELSE verification_status
                    END
                    """
                )
            )


def init_db() -> None:
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_surveillance_site_columns()

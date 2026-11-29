"""Database engine, session management, and transaction helpers."""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.config import get_database_url, get_db_settings
from src.db.models import Base


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with connection pooling."""
    url = database_url or get_database_url()
    settings = get_db_settings()

    if url.startswith("sqlite"):
        return create_engine(url, echo=settings["echo"], future=True)

    return create_engine(
        url,
        pool_size=settings["pool_size"],
        max_overflow=settings["max_overflow"],
        pool_timeout=settings["pool_timeout"],
        pool_recycle=settings["pool_recycle"],
        pool_pre_ping=True,
        echo=settings["echo"],
        future=True,
    )


def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Return a configured sessionmaker."""
    eng = engine or create_db_engine()
    return sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)


@contextmanager
def get_db_session(engine: Engine | None = None) -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of operations."""
    factory = get_session_factory(engine)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(engine: Engine | None = None) -> None:
    """Create all tables defined on Base."""
    eng = engine or create_db_engine()
    Base.metadata.create_all(bind=eng)


def check_db_connection(engine: Engine | None = None) -> bool:
    """Verify database connectivity."""
    eng = engine or create_db_engine()
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False

"""Połączenie z bazą danych PostgreSQL i fabryka sesji SQLAlchemy."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    """Klasa bazowa dla wszystkich modeli (encji) bazy danych."""


def get_session() -> Iterator[Session]:
    """Zależność FastAPI: jedna sesja bazy danych na żądanie HTTP."""
    with SessionLocal() as session:
        yield session

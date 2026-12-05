"""Engine, sessão e ajustes do SQLite. A mesma base de código atende SQLite, PostgreSQL e MySQL."""

import sqlite3
from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

SessionLocal = sessionmaker(expire_on_commit=False)
_engine: Engine | None = None


def configurar(url: str) -> Engine:
    global _engine
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 5}
    _engine = create_engine(url, **kwargs)
    SessionLocal.configure(bind=_engine)
    return _engine


def engine() -> Engine:
    if _engine is None:
        raise RuntimeError("Banco não configurado. Chame configurar() primeiro.")
    return _engine


@event.listens_for(Engine, "connect")
def _pragmas_sqlite(dbapi_conn, _record) -> None:
    if isinstance(dbapi_conn, sqlite3.Connection):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()


def get_db() -> Iterator[Session]:
    """Uma sessão por requisição. Os serviços fazem commit; exceções desfazem a transação."""
    with SessionLocal() as db:
        yield db

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


class RawBase(DeclarativeBase):
    pass


def make_engine(url: str):
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=3600)

    @event.listens_for(engine, "connect")
    def _tz(dbapi_conn, _):
        with dbapi_conn.cursor() as cur:
            cur.execute("SET time_zone = '+09:00'")

    return engine


app_engine = make_engine(settings.app_db_url) if settings.app_db_url else None
raw_engine = make_engine(settings.raw_db_url) if settings.raw_db_url else None
AppSession = sessionmaker(bind=app_engine, expire_on_commit=False)
RawSession = sessionmaker(bind=raw_engine)


def get_db():
    with AppSession() as db:
        yield db


def get_raw():
    with RawSession() as db:
        yield db

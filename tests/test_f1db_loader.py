"""F1DB is loaded by a restricted database user, never a superuser. Needs the local database."""
import os

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.history.f1db import loader_engine

load_dotenv()


def _reachable(url):
    try:
        with create_engine(url).connect():
            return True
    except Exception:
        return False


ADMIN = os.environ.get("SYNC_DATABASE_URL")
LOADER = os.environ.get("F1DB_LOADER_URL")
pytestmark = pytest.mark.skipif(not ADMIN or not _reachable(ADMIN), reason="local database not available")


def test_loader_refuses_a_superuser_connection():
    with pytest.raises(ValueError, match="superuser"):
        loader_engine(ADMIN)


@pytest.mark.skipif(not LOADER, reason="F1DB_LOADER_URL not set: run setup_f1db_loader.py")
def test_loader_user_cannot_touch_public():
    e = loader_engine(LOADER)
    for stmt in ("create table public.f1db_probe (x int)", "drop table public.sessions",
                 "select 1 from public.sessions"):
        with e.connect() as c, pytest.raises(DBAPIError):
            c.execute(text(stmt))

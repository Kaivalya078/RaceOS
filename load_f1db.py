"""Load the pinned F1DB release into schema f1db of the local database.

Usage: python load_f1db.py
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import text

from app.history import F1DB_VERSION
from app.history.f1db import download_release, load_into_schema, loader_engine

load_dotenv()

if __name__ == "__main__":
    if not os.environ.get("F1DB_LOADER_URL"):
        raise SystemExit("F1DB_LOADER_URL is not set: run `python setup_f1db_loader.py` once first.")
    e = loader_engine(os.environ["F1DB_LOADER_URL"])
    sql = download_release(F1DB_VERSION, Path("cache/f1db"))
    load_into_schema(e, sql)
    with e.connect() as c:
        for t in ("race", "driver", "race_data"):
            print(t, c.execute(text(f"select count(*) from f1db.{t}")).scalar())
    print(f"F1DB {F1DB_VERSION} loaded.")

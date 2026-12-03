"""Load the pinned F1DB release into schema f1db of the local database.

Usage: python load_f1db.py
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from app.history import F1DB_VERSION
from app.history.f1db import download_release, load_into_schema

load_dotenv()

if __name__ == "__main__":
    e = create_engine(os.environ["SYNC_DATABASE_URL"])
    sql = download_release(F1DB_VERSION, Path("cache/f1db"))
    load_into_schema(e, sql)
    with e.connect() as c:
        for t in ("race", "driver", "race_data"):
            print(t, c.execute(text(f"select count(*) from f1db.{t}")).scalar())
    print(f"F1DB {F1DB_VERSION} loaded.")

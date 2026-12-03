"""One-time setup: create the restricted database user that loads F1DB, and save its URL in .env.

The F1DB dump is third-party SQL. Loading it as `postgres` (a superuser) would let a bad release drop the Project 1
tables in `public` or run shell commands in the database container. `f1db_loader` is not a superuser, owns only schema
f1db, and has no rights on `public`. The password is generated here and written straight into .env; it is never printed.

Usage: python setup_f1db_loader.py   (safe to run again: it resets the password)
"""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

load_dotenv()

if __name__ == "__main__":
    admin = make_url(os.environ["SYNC_DATABASE_URL"])
    password = secrets.token_urlsafe(24)
    e = create_engine(admin)
    with e.begin() as c:
        exists = c.execute(text("select 1 from pg_roles where rolname = 'f1db_loader'")).scalar()
        verb = "ALTER" if exists else "CREATE"
        c.execute(text(f"{verb} ROLE f1db_loader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT "
                       f"PASSWORD '{password}'"))
        c.execute(text(f'GRANT CONNECT, CREATE ON DATABASE "{admin.database}" TO f1db_loader'))
        c.execute(text("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
        c.execute(text("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC"))
        c.execute(text("CREATE SCHEMA IF NOT EXISTS f1db"))
        c.execute(text("ALTER SCHEMA f1db OWNER TO f1db_loader"))
    url = admin.set(username="f1db_loader", password=password).render_as_string(hide_password=False)
    env = Path(".env")
    lines = [ln for ln in env.read_text(encoding="utf-8").splitlines() if not ln.startswith("F1DB_LOADER_URL=")]
    env.write_text("\n".join([*lines, f"F1DB_LOADER_URL={url}"]) + "\n", encoding="utf-8")
    print("f1db_loader ready; F1DB_LOADER_URL written to .env (password not shown).")

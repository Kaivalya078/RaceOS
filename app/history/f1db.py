"""Download a pinned F1DB release and load it into its own Postgres schema."""
import hashlib
import urllib.request
import zipfile
from pathlib import Path

ASSET = "f1db-sql-postgresql.zip"
BASE_URL = "https://github.com/f1db/f1db/releases/download"


def pinned_sha256(version: str) -> str:
    from app.history import F1DB_SHA256
    if version not in F1DB_SHA256:
        raise ValueError(f"no pinned SHA-256 for F1DB {version}: add it to F1DB_SHA256 in app/history/__init__.py")
    return F1DB_SHA256[version]


def verify_sha256(path: Path, expected: str) -> None:
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"checksum mismatch for {path.name}")


def download_release(version: str, dest: Path) -> Path:
    """Fetch the release into dest/<version>/ and check it against the hash pinned in the repo; returns the .sql
    path. Reuses a cached zip that still matches."""
    expected = pinned_sha256(version)
    folder = dest / version
    folder.mkdir(parents=True, exist_ok=True)
    zip_path = folder / ASSET
    try:
        verify_sha256(zip_path, expected)
    except (ValueError, FileNotFoundError):
        urllib.request.urlretrieve(f"{BASE_URL}/{version}/{ASSET}", zip_path)
        verify_sha256(zip_path, expected)
    sql = folder / "f1db-sql-postgresql.sql"
    if not sql.exists():
        with zipfile.ZipFile(zip_path) as z:
            z.extract(sql.name, folder)
    return sql


def loader_engine(url: str):
    """Engine for loading F1DB, refusing a superuser: the dump is third-party SQL, so it runs as a user that owns only
    schema f1db and has no rights on public (see setup_f1db_loader.py)."""
    from sqlalchemy import create_engine, text
    e = create_engine(url)
    with e.connect() as c:
        if c.execute(text("select rolsuper from pg_roles where rolname = current_user")).scalar():
            raise ValueError("refusing to load F1DB as a superuser: set F1DB_LOADER_URL (run setup_f1db_loader.py)")
    return e


def load_into_schema(engine, sql_path: Path, schema: str = "f1db") -> None:
    """Drop and recreate `schema`, then run the dump into it, in one transaction."""
    conn = engine.raw_connection()
    try:
        cur = conn.cursor()
        cur.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE; CREATE SCHEMA "{schema}"')
        cur.execute(f'SET LOCAL search_path TO "{schema}"')
        cur.execute(sql_path.read_text(encoding="utf-8"))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

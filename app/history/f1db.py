"""Download a pinned F1DB release and load it into its own Postgres schema."""
import hashlib
import urllib.request
import zipfile
from pathlib import Path

ASSET = "f1db-sql-postgresql.zip"
BASE_URL = "https://github.com/f1db/f1db/releases/download"


def verify_sha256(path: Path, checksums_txt: str) -> None:
    expected = {line.split()[1].lstrip("*"): line.split()[0] for line in checksums_txt.splitlines() if line.strip()}
    if path.name not in expected:
        raise ValueError(f"no checksum for {path.name}")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected[path.name]:
        raise ValueError(f"checksum mismatch for {path.name}")


def download_release(version: str, dest: Path) -> Path:
    """Fetch and verify the release into dest/<version>/; returns the .sql path. Reuses a verified cached zip."""
    folder = dest / version
    folder.mkdir(parents=True, exist_ok=True)
    sums = folder / "checksums_sha256.txt"
    if not sums.exists():
        urllib.request.urlretrieve(f"{BASE_URL}/{version}/checksums_sha256.txt", sums)
    zip_path = folder / ASSET
    try:
        verify_sha256(zip_path, sums.read_text())
    except (ValueError, FileNotFoundError):
        urllib.request.urlretrieve(f"{BASE_URL}/{version}/{ASSET}", zip_path)
        verify_sha256(zip_path, sums.read_text())
    sql = folder / "f1db-sql-postgresql.sql"
    if not sql.exists():
        with zipfile.ZipFile(zip_path) as z:
            z.extract(sql.name, folder)
    return sql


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

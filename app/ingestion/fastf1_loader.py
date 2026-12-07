"""Ingest F1 sessions from FastF1 into Postgres.

Account safety (FastF1 uses Kaivalya's F1TV login): one process at a time, sessions one after
another with PAUSE_S between them, FastF1 cache always on, never log in or touch credentials here.
"""
import os
import time
import warnings
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import fastf1
import pandas as pd
from dotenv import load_dotenv
from fastf1.exceptions import F1AuthError, RateLimitExceededError
from sqlalchemy import create_engine, delete, insert, select, text

from app.ingestion.transform import (
    corner_rows,
    fastest_lap_numbers,
    lap_rows,
    result_rows,
    session_slug,
    telemetry_rows,
)
from app.models import F1Session, Lap, Result

warnings.filterwarnings("ignore", category=FutureWarning)
load_dotenv()

PAUSE_S = 10
AUTH_MESSAGE = "F1TV login expired or missing. Run: python -m fastf1 auth f1tv --authenticate"
_SETTLE = timedelta(hours=3)  # a session is only ingested once it has surely finished


class AuthExpired(RuntimeError):
    """Stop everything: Kaivalya has to log in again himself."""


@lru_cache
def engine():
    return create_engine(os.environ["SYNC_DATABASE_URL"])


@lru_cache
def _cache():
    path = os.getenv("FASTF1_CACHE_PATH", "./cache/fastf1")
    os.makedirs(path, exist_ok=True)
    fastf1.Cache.configure(cache_dir=path)


def is_auth_error(exc: BaseException) -> bool:
    return isinstance(exc, (F1AuthError, RateLimitExceededError, AuthExpired)) or \
        "No F1 account credentials" in str(exc)


def token_ok() -> bool:
    """True if FastF1 has a stored, unexpired F1TV token. Never signs in, never exposes the token."""
    from fastf1.internals.f1account import token_manager
    tok = token_manager.get_stored()
    return tok is not None and tok.is_valid()


def sessions_to_ingest(event: pd.Series, now: datetime, done: set[str], force: bool) -> list[str]:
    out = []
    for i in range(1, 6):
        name, start = event.get(f"Session{i}"), event.get(f"Session{i}DateUtc")
        if not name or pd.isna(start):
            continue
        try:
            slug = session_slug(name)
        except ValueError:
            continue
        if pd.Timestamp(start).to_pydatetime() + _SETTLE > now:
            continue
        if slug in done and not force:
            continue
        out.append(slug)
    return out


def _session_name(event: pd.Series, slug: str) -> str:
    for i in range(1, 6):
        name = event.get(f"Session{i}")
        if name and session_slug_or_none(name) == slug:
            return name
    raise ValueError(f"{slug} not in event")


def session_slug_or_none(name: str) -> str | None:
    try:
        return session_slug(name)
    except ValueError:
        return None


def ingested(year: int, rnd: int) -> set[str]:
    with engine().connect() as c:
        rows = c.execute(select(F1Session.session_type).where(
            F1Session.year == year, F1Session.round_number == rnd)).scalars()
        return set(rows)


def load_kwargs(laps_only: bool) -> dict:
    """Messages stay on in laps-only mode: race control is what marks track-limits-deleted laps."""
    return {"laps": True, "telemetry": not laps_only, "weather": True, "messages": True}


def ingest_session(year: int, rnd: int, session_name: str, laps_only: bool = False) -> int:
    """Load one session and replace its rows. Returns session_id. laps_only skips telemetry and corners."""
    _cache()
    slug = session_slug(session_name)
    s = fastf1.get_session(year, rnd, session_name)
    s.load(**load_kwargs(laps_only))
    try:
        laps = s.laps
    except Exception:
        laps = pd.DataFrame()
    if laps.empty:
        if not token_ok():
            raise AuthExpired(AUTH_MESSAGE)
        raise RuntimeError(f"No lap data for {year} R{rnd} {slug}")

    ev = s.event
    results = result_rows(s.results, 0)
    lrows = lap_rows(laps, 0)
    fastest = {} if laps_only else fastest_lap_numbers(laps)

    ci = s.get_circuit_info()
    ref_lap = None if laps_only else laps.pick_fastest()
    corners = corner_rows(ci.corners, ref_lap.get_telemetry()) if ref_lap is not None else []

    with engine().begin() as c:
        c.execute(delete(F1Session).where(F1Session.year == year, F1Session.round_number == rnd,
                                          F1Session.session_type == slug))
        sid = c.execute(insert(F1Session).returning(F1Session.session_id), {
            "year": year, "round_number": rnd, "event_name": ev["EventName"], "location": ev["Location"],
            "country": ev["Country"], "session_type": slug, "session_name": session_name,
            "session_date": s.date, "rotation": float(ci.rotation), "corners": corners,
        }).scalar_one()

        codes = {r["driver_id"]: r for r in results} | {r["driver_id"]: {} for r in lrows if r["driver_id"]}
        for code, r in codes.items():
            c.execute(text("""
                INSERT INTO drivers (driver_id, full_name, team, nationality, number)
                VALUES (:id, :name, :team, '', 0)
                ON CONFLICT (driver_id) DO UPDATE SET full_name = EXCLUDED.full_name, team = EXCLUDED.team
            """), {"id": code, "name": r.get("full_name") or code, "team": r.get("team") or ""})

        if results:
            c.execute(insert(Result), [{**r, "session_id": sid} for r in results])
        lap_ids = {}
        if lrows:
            stmt = insert(Lap).returning(Lap.lap_id, Lap.driver_id, Lap.lap_number, sort_by_parameter_order=True)
            for row in c.execute(stmt, [{**r, "session_id": sid} for r in lrows]):
                lap_ids[(row.driver_id, row.lap_number)] = row.lap_id

        w = s.weather_data
        if w is not None and not w.empty:
            wd = pd.DataFrame({
                "session_id": sid, "timestamp": w["Time"].dt.total_seconds(), "air_temp": w["AirTemp"],
                "track_temp": w["TrackTemp"], "humidity": w["Humidity"], "wind_speed": w["WindSpeed"],
                "wind_dir": w["WindDirection"], "rainfall": w["Rainfall"].astype(bool)})
            wd.to_sql("weather", c, if_exists="append", index=False, method="multi")

        for code, n in fastest.items():
            lap = laps[(laps["Driver"] == code) & (laps["LapNumber"] == n)].iloc[0]
            try:
                tel = lap.get_telemetry()
            except Exception as e:  # one driver's missing telemetry must not sink the session
                print(f"  telemetry unavailable for {code} lap {n}: {e}")
                continue
            telemetry_rows(tel, lap_ids[(code, n)]).to_sql(
                "telemetry", c, if_exists="append", index=False, method="multi", chunksize=500)
    print(f"  {year} R{rnd} {slug}: {len(lrows)} laps, {len(fastest)} fastest-lap telemetry traces")
    return sid


def ingest_weekend(year: int, rnd: int, force: bool = False, only: str | None = None, laps_only: bool = False) -> None:
    _cache()
    event = fastf1.get_event(year, rnd)
    todo = sessions_to_ingest(event, datetime.now(timezone.utc).replace(tzinfo=None), ingested(year, rnd), force)
    if only:
        todo = [s for s in todo if s == only] or ([only] if force else [])
    for i, slug in enumerate(todo):
        if i:
            time.sleep(PAUSE_S)
        try:
            ingest_session(year, rnd, _session_name(event, slug), laps_only)
        except Exception as e:
            if is_auth_error(e):
                raise AuthExpired(AUTH_MESSAGE) from e
            print(f"  FAILED {year} R{rnd} {slug}: {e}")

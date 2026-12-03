"""Our career totals must equal F1DB's own precomputed totals. Needs the local database with F1DB loaded."""
import os
from collections import defaultdict

import pandas as pd
import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from app.history.build import career_totals

load_dotenv()


def _engine():
    try:
        e = create_engine(os.environ["SYNC_DATABASE_URL"])
        with e.connect() as c:
            c.execute(text("select 1 from f1db.race limit 1"))
        return e
    except Exception:
        return None


E = _engine()
pytestmark = pytest.mark.skipif(E is None, reason="local database with schema f1db not available")
FIELDS = {"wins": "total_race_wins", "podiums": "total_podiums", "starts": "total_race_starts",
          "entries": "total_race_entries", "poles": "total_pole_positions", "fastest_laps": "total_fastest_laps"}


def _mismatches(key: str, table: str, dedupe: bool) -> list:
    rows = pd.read_sql("select * from f1db.race_data where type = 'RACE_RESULT'", E).to_dict("records")
    by = defaultdict(list)
    for r in rows:
        by[r[f"{key}_id"]].append(r)
    totals = pd.read_sql(f"select * from f1db.{table}", E).set_index("id").to_dict("index")
    bad = []
    for id_, want in totals.items():
        got = career_totals(by.get(id_, []), dedupe=dedupe)
        diff = {f: (got[f], want[c]) for f, c in FIELDS.items() if got[f] != want[c]}
        if diff:
            bad.append((id_, diff))
    return bad


def test_driver_totals_match_f1db():
    assert _mismatches("driver", "driver", dedupe=True)[:10] == []


def test_constructor_totals_match_f1db():
    assert _mismatches("constructor", "constructor", dedupe=False)[:10] == []


def test_exported_career_points_match_f1db():
    """Points on driver and constructor pages are F1DB's own totals (they include sprints and follow the
    constructors' championship rules, which summing race rows cannot reproduce)."""
    import json
    from pathlib import Path

    root = Path("web/data/history")
    if not root.exists():
        pytest.skip("run export.py first")
    bad = []
    for kind, table in (("drivers", "driver"), ("constructors", "constructor")):
        want = pd.read_sql(f"select id, total_points from f1db.{table}", E).set_index("id")["total_points"]
        for id_, pts in want.items():
            got = json.loads((root / kind / f"{id_}.json").read_text(encoding="utf-8"))["totals"]["points"]
            if abs(got - float(pts)) > 0.001:
                bad.append((id_, got, float(pts)))
    assert bad[:10] == []

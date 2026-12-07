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


def test_leaderboard_lines_sum_to_f1db_career_totals():
    """Every driver's and team's season lines in leaders.json add up to F1DB's wins, poles, titles and
    championship points."""
    import json
    from collections import Counter
    from pathlib import Path

    lines = json.loads(Path("web/public/data/history/leaders.json").read_text(encoding="utf-8"))
    for key, table in (("d", "driver"), ("c", "constructor")):
        got = Counter()
        for _y, i, _s, wins, _p, poles, _fl, pts, title in lines[key]:
            got[(i, "pts")] += pts
            got[(i, "w")] += wins
            got[(i, "p")] += poles
            got[(i, "t")] += title
        with E.connect() as c:
            want = c.execute(text(f"select id, total_race_wins, total_pole_positions, total_championship_wins, "
                                  f"total_championship_points from f1db.{table}")).all()
        bad = [(i, w, p, t, pts) for i, w, p, t, pts in want
               if (got[(i, "w")], got[(i, "p")], got[(i, "t")], round(got[(i, "pts")], 2)) != (w, p, t, float(pts))]
        assert bad[:5] == []


def test_engine_totals_match_f1db():
    """Engine wins, poles and constructors' titles on the Engines pages equal F1DB's own engine totals."""
    import json
    from pathlib import Path

    got = {x["id"]: (x["wins"], x["poles"], x["c_titles"])
           for x in json.loads(Path("web/data/history/engine-index.json").read_text(encoding="utf-8"))}
    with E.connect() as c:
        want = c.execute(text("select id, total_race_wins, total_pole_positions, total_championship_wins "
                              "from f1db.engine_manufacturer")).all()
    assert [(i, got.get(i), (w, p, t)) for i, w, p, t in want if got.get(i) != (w, p, t)][:5] == []


def test_predictor_backtests_every_run_2026_race():
    """Every 2026 race with results has a walk-forward prediction, and the summary metrics are numbers."""
    import json
    import math
    from pathlib import Path

    p = json.loads(Path("web/data/history/predictor.json").read_text(encoding="utf-8"))
    with E.connect() as c:
        run = c.execute(text("select count(distinct race_id) from f1db.race_data d "
                             "join f1db.race r on r.id = d.race_id "
                             "where r.year = 2026 and d.type = 'RACE_RESULT'")).scalar()
    assert sum(r["year"] == 2026 for r in p["races"]) == run
    assert all(isinstance(v, float) and not math.isnan(v)
               for call in p["summary"].values() for m in call.values() for v in m.values())

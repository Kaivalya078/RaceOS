# Historical laps ingest Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Load laps and weather (no telemetry) for 2018–2024 into Postgres for predictor training, without them reaching the site.

**Architecture:** A `laps_only` flag threads `ingest_season.py --laps-only` → `ingest_weekend` → `ingest_session`, which then loads
without telemetry and skips corners and fastest-lap traces. `export.py` keeps only seasons >= 2025. The cache goes on D: via an env var.

**Tech Stack:** Python, FastF1, SQLAlchemy/Postgres, pytest.

**Spec:** docs/superpowers/specs/2026-12-07-raceos-historical-laps-ingest-design.md

## Global Constraints
- Site seasons start at 2025: `SITE_FROM_YEAR = 2025`.
- Laps-only load: `laps=True, telemetry=False, weather=True, messages=True` (messages are what mark track-limits-deleted laps, so `is_valid` needs them).
- One ingest process at a time, 10 s pauses (unchanged). Kaivalya runs the long ingests in his own terminal.
- Cache path: `FASTF1_CACHE_PATH=D:\raceos-cache\fastf1`.
- pytest green, ruff clean.

## Review Focus
- A laps-only session stores `corners = []` and no telemetry rows; nothing downstream that reads 2018–24 may expect them (only export did, and it is filtered).
- Re-running without `--force` skips already-ingested sessions (existing resume logic, unchanged).
- A full (non-laps-only) ingest behaves exactly as before: the default stays `laps_only=False`.

---

### Task 1: Laps-only ingest mode

**Files:**
- Modify: `app/ingestion/fastf1_loader.py` (`ingest_session`, `ingest_weekend`)
- Modify: `ingest_season.py`, `ingest.py`
- Test: `tests/test_loader.py`

**Interfaces:**
- Produces: `load_kwargs(laps_only: bool) -> dict`; `ingest_session(year, rnd, session_name, laps_only: bool = False) -> int`;
  `ingest_weekend(year, rnd, force=False, only=None, laps_only: bool = False) -> None`.

- [ ] **Step 1: Write the failing tests** in `tests/test_loader.py`

```python
def test_load_kwargs_full():
    assert load_kwargs(False) == {"laps": True, "telemetry": True, "weather": True, "messages": True}

def test_load_kwargs_laps_only_keeps_messages_for_validity():
    assert load_kwargs(True) == {"laps": True, "telemetry": False, "weather": True, "messages": True}
```

- [ ] **Step 2: Run** `pytest tests/test_loader.py -v`. Expected: ImportError on `load_kwargs`.
- [ ] **Step 3: Implement.** Add `load_kwargs`; `ingest_session` calls `s.load(**load_kwargs(laps_only))`, and when `laps_only` sets
  `corners = []` and skips the fastest-lap telemetry loop (the `ref_lap.get_telemetry()` line must not run). `ingest_weekend` passes
  `laps_only` through. `ingest_season.py` and `ingest.py` pass `laps_only="--laps-only" in sys.argv` and document the flag in its usage docstring.
- [ ] **Step 4: Run** `pytest -q && ruff check .`. Expected: all pass, no ruff errors.
- [ ] **Step 5: Commit** `feat(ingest): --laps-only mode (no telemetry) for training seasons`

### Task 2: Keep pre-2025 seasons off the site

**Files:**
- Modify: `export.py` (`main`)
- Test: `tests/test_export_build.py`

**Interfaces:**
- Produces: `SITE_FROM_YEAR = 2025`; `site_sessions(sessions: pd.DataFrame) -> pd.DataFrame` in `export.py`.

- [ ] **Step 1: Write the failing test**

```python
def test_site_sessions_drops_training_seasons():
    from export import site_sessions
    df = pd.DataFrame({"year": [2018, 2024, 2025, 2026]})
    assert site_sessions(df)["year"].tolist() == [2025, 2026]
```

- [ ] **Step 2: Run** `pytest tests/test_export_build.py -v`. Expected: ImportError.
- [ ] **Step 3: Implement** `site_sessions` (filter `year >= SITE_FROM_YEAR`) and apply it to `sessions` in `main` before the loop.
  The history export gets `p1` from this loop, so old races stay unlinked automatically.
- [ ] **Step 4: Run** `pytest -q && ruff check .`. Expected: green.
- [ ] **Step 5: Commit** `feat(export): site shows 2025+ only; older seasons are training data`

### Task 3: Smoke run, then hand over phase 1

- [ ] **Step 1:** Start Docker Desktop and `raceos-db`. Check that the F1TV token is valid (`token_ok()`). If it isn't, Kaivalya runs `python -m fastf1 auth f1tv --authenticate`.
- [ ] **Step 2:** One weekend as a smoke test: `FASTF1_CACHE_PATH=D:\raceos-cache\fastf1 python ingest.py 2024 1 --laps-only`. Expected: 5 sessions, lap counts printed, no telemetry lines.
- [ ] **Step 3:** Check in SQL: 2024 R1 sessions have laps with non-null `compound`, `tyre_life`/age and `is_valid`, and 0 telemetry rows.
- [ ] **Step 4:** Give Kaivalya the phase-1 commands for his own terminal, one season at a time:
  `$env:FASTF1_CACHE_PATH="D:\raceos-cache\fastf1"; python ingest_season.py 2024 --laps-only` (then 2023, 2022).
- [ ] **Step 5:** After they finish: count sessions and laps per year (2022–24) and report any `FAILED` rounds. Next comes the predictor brainstorm (era handling + ablation).

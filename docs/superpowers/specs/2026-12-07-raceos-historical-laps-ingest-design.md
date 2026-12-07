# Historical laps ingest (2018–2024) — short design

## Why
Training data for the race predictor's practice-pace features. Laps exist only for 2025–26 today, so the model
cannot learn how practice pace relates to results. 2026 brought new cars, so old seasons teach the *general*
relationship (practice gap → result, variation across tracks and teams), not 2026 pace itself.

## Goals / non-goals
- Goal: laps (time, compound, tyre age, validity, stint) + weather for every session, 2018–2024, in the same Postgres.
- Goal: phased. Phase 1 = 2022–2024, then an ablation (with vs without practice features). Phase 2 = 2018–2021 only
  if phase 1 shows practice pace helps.
- Non-goal: telemetry, corners or replay for old seasons; old seasons on the site.
- Anti-goal: filling C: (15 GB free), or blowing up the site's deploy size.

## Approaches
- **A (picked):** same DB, a laps-only ingest mode, FastF1 cache on D:, export limited to 2025+. One feature path for
  old and new seasons.
- B: parquet on D:, which needs a second data path that must match Postgres. More code, so rejected.
- C: full ingest with telemetry. Hours longer and tens of GB more for data training never uses, so rejected.

## Design
- `ingest_season.py <year> --laps-only`: `s.load(laps=True, telemetry=False, weather=True, messages=False)`; skip
  corners and fastest-lap telemetry. Everything else is unchanged (resumable, one process, 10 s pauses).
- Cache: `FASTF1_CACHE_PATH=D:\raceos-cache\fastf1` (env only, no code change).
- `export.py`: only sessions with year >= 2025 become site pages.
- Kaivalya runs each season in his own terminal (F1TV token, long runs).

## Left for the next design (predictor)
Era handling for 2026 (relative features such as % to session fastest so they carry across eras, plus an era flag
and/or weighting toward recent seasons) and the ablation on the Predictor page. That gets its own brainstorm after phase 1.

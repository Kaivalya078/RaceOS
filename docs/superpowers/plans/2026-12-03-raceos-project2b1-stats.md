# RaceOS 2b-1 Stats Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Records, Leaderboards, Trends, Nations and On this day pages, computed from F1DB.

**Architecture:** A pure-Python module `app/history/stats.py` turns F1DB rows into five payloads; `export_history`
calls it and writes three build-only files (`web/data/history/records.json`, `trends.json`, `nations.json` +
`nations/<id>.json`) and two shipped files (`web/public/data/history/leaders.json`, `onthisday.json`). Next.js
pages render the build-only ones statically; two client components fetch the shipped ones.

**Tech Stack:** Python 3 / pandas / pytest; Next.js 16 static export / vitest.

**Spec:** `docs/superpowers/specs/2026-12-03-raceos-project2b1-stats-design.md`

## Global Constraints

- Counting = `career_totals` (race results); points = championship points from season standings.
- Streaks/droughts count Grands Prix the driver/team entered; sprints never count.
- Win % in Leaderboards needs ≥ 10 starts in range; Records win rate needs ≥ 20 career starts.
- Shipped JSON each < 300 KB; whole site < 15,000 files, < 100 MB.
- Nav: sidebar group "Stats" with Records, Leaderboards, Trends, Nations, On this day; current item marked via
  `main[data-section]`.

## Review Focus

1. Shared drives (two drivers, one car, pre-1960): a driver counts once per race (dedupe), team once per position.
2. Drivers with no date of birth: excluded from age records, not crashing them.
3. Countries without an alpha-2 code (historic states): page still renders, no flag.
4. Leaderboard range with nobody qualifying for win %: empty-state line, not an empty table.
5. On this day for 29 February and for a date with no events: a "nothing on this day" line.

---

### Task 1: `app/history/stats.py` + export wiring

**Files:** Create `app/history/stats.py`, `tests/test_history_stats.py`; modify `app/history/export.py`,
`tests/test_history_db.py`.

**Interfaces — Produces** (rows are F1DB `race_data` RACE_RESULT dicts enriched with `year`, `round`, `date`,
`slug`, `name` of their race):
- `season_lines(results, standings, dedupe) -> list[list]` — `[year, id, starts, wins, podiums, poles, fl, pts, title]`
  per (year, driver|constructor); `pts`/`title` from standings rows `{year, id, points, championship_won}`.
- `records(lines_d, lines_c, results, dob) -> list[dict]` — `{key, title, group: "drivers"|"teams",
  kind: "count"|"days"|"pct"|"grid", rows: [{id, value, year?, race?: {year, slug, name}}]}` (10 rows).
- `trends(results, last_race_id) -> dict` — `{after, drivers: [...], teams: [...]}`, each entry
  `{id, streaks: {points, podiums, finishes}, since: {win, podium, pole: {n, race|None}}, form: {last5, season}}`.
- `nations(drivers, constructors, races_with_winner, lines_d) -> (index, pages)`.
- `on_this_day(races, drivers, results, deciders) -> list[list]` — `[mmdd, year, kind, ...]`,
  kinds `race` (name, slug, winner), `born` (id), `win1` (id, slug, name), `title` (id, slug, name).

- [ ] Step 1: tests in `tests/test_history_stats.py` with tiny hand-made rows: season_lines dedupes a shared
  drive; records gives youngest winner by age in days and skips a driver with no DOB; win streak counts only the
  driver's own races; trends counts a running points streak and "since last win" with the race; nations home win;
  on_this_day keys by `MM-DD` incl. a 29 Feb birthday.
- [ ] Step 2: run `pytest tests/test_history_stats.py` → FAIL (module missing).
- [ ] Step 3: implement `stats.py`.
- [ ] Step 4: run → PASS.
- [ ] Step 5: wire into `export_history` (new `public` dir argument = `web/public/data/history`); DB test: summing
  all `leaders.json` driver lines gives F1DB `total_race_wins` and `total_championship_wins` for every driver.
- [ ] Step 6: `pytest -q`, `ruff check .`, run `export.py`; check file sizes; commit.

### Task 2: `web/lib/stats.ts`

**Interfaces — Produces:** `type Line = [number, string, number, number, number, number, number, number, number]`;
`aggregate(lines, from, to, metric) -> {id, starts, wins, podiums, poles, fl, pts, titles, pct}[]` sorted by metric
(pct only ≥ 10 starts); `fmtValue(value, kind)` (`days` → "19y 191d", `pct` → "45.2%", `grid` → "P22");
getters in `lib/history.ts`: `getRecords`, `getTrends`, `getNations`, `getNation(id)`, `nationParams`.

- [ ] Step 1: `lib/stats.test.ts` — aggregate sums only years in range, ranks by wins, drops < 10 starts from pct;
  fmtValue cases above. Run → FAIL. Implement. Run → PASS. Commit.

### Task 3: pages, nav, styles

**Files:** `app/records/page.tsx`, `app/stats/page.tsx` + `components/Leaderboard.tsx`, `app/trends/page.tsx`,
`app/nations/page.tsx`, `app/nations/[id]/page.tsx`, `app/on-this-day/page.tsx` + `components/OnThisDay.tsx`,
`components/SideNav.tsx`, `app/globals.css`.

- [ ] Step 1: pages reuse `Flag`, `TeamBadge`/`Stripe`, `.tbl` tables and `hero hero-text` headers.
- [ ] Step 2: `npm run typecheck`, eslint, vitest, `npm run build`; link check 0 broken; browser check each page
  at 1440 and 390 px, 0 console errors.
- [ ] Step 3: commit, push branch `feat/2b1-stats`, preview deploy (with `vercel-output-config.json`), PR.

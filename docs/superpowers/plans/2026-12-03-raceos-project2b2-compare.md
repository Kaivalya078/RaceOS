# RaceOS 2b-2 Compare Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Head to head, Teammate path, Compare circuits and Engines pages from F1DB.

**Architecture:** Pure functions in `app/history/compare.py` build the payloads; `_export_compare` in
`app/history/export.py` writes shipped files under `web/public/data/history/` (`people.json`, `teammates.json`,
`circuit-cards.json`, `h2h/<driver>.json`) and build-only `web/data/history/engine-index.json` + `engines/<id>.json`.
Browser maths (head-to-head scoring, shortest path) live in `web/lib/h2h.ts`.

**Spec:** `docs/superpowers/specs/2026-12-03-raceos-project2b2-compare-design.md`

## Global Constraints

- Teammates = same race, same constructor, both started. Grands Prix only. Shared drive = best row per race.
- Under 15,000 files in the build.

## Review Focus

1. Two drivers who never raced together: "never started the same race" line, not an empty table.
2. Same driver picked twice / unknown id in the URL: fall back to defaults.
3. No teammate chain (isolated driver): "no chain" line.
4. Engine maker with no wins or titles: page renders with blanks.
5. Circuit with no run races yet (new venue): card renders without winners.

---

### Task 1: `app/history/compare.py` + export wiring

**Produces:**
- `driver_rows(results) -> dict[id, list[list]]` — per driver, races started, best row per race, in order:
  `[year, round, slug, constructor, pos|None, qpos|None, points]`.
- `teammate_graph(results) -> {"ids": [...], "teams": [...], "adj": [[[j, year, team_index], ...], ...]}` — edge
  label = first season they shared and that team.
- `circuit_cards(circuits, races, results) -> list[dict]` — `{id, name, place, cc, length, turns, type, direction,
  races, first, last, winners: [[id, n]]×≤3, teams: [[id, n]]×≤3, pole_win: pct|None}`.
- `engine_payloads(engines, entries, results, con_standings, champions) -> (index, pages)`.

- [ ] Tests `tests/test_history_compare.py`: shared drive kept once at best; teammate edge carries first shared year;
  pole→win %; engine drivers' title goes to the champion's most-used engine. Run → FAIL, implement, → PASS.
- [ ] Wire into export; DB test: engine wins, poles and constructors' titles equal F1DB `engine_manufacturer` totals.
- [ ] pytest, ruff, export; commit.

### Task 2: `web/lib/h2h.ts`

**Produces:** `type Row = [number, number, string, string, number|null, number|null, number]`;
`headToHead(a: Row[], b: Row[]) -> {shared, finish: [n, n], quali: [n, n], mates: {races, finish, quali}, rows}`;
`career(rows, titles) -> {starts, wins, podiums, poles?, points, titles}`;
`shortestPath(graph, from, to) -> {id, year, team}[] | null` (BFS).

- [ ] `lib/h2h.test.ts`: classified beats DNF; neither classified scores nothing; teammate subset; BFS finds a
  2-link chain and returns null when disconnected; same driver → path of one. FAIL → implement → PASS; commit.

### Task 3: pages, nav, links

`app/head-to-head`, `app/teammate-path`, `app/compare-circuits` (client components `HeadToHead`, `TeammatePath`,
`CircuitCompare`, shared `DriverPick`), `app/engines` + `[id]`, SideNav, circuit page link, CSS.

- [ ] typecheck, eslint, vitest, build, link check 0 broken, browser check 1440/390 px with 0 console errors;
  commit, push, preview deploy, PR.

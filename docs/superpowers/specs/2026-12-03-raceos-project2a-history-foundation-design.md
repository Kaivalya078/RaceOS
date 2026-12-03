# RaceOS rehaul — Project 2a: history foundation — design

Date: 2026-12-03 · Status: draft for approval

Parent spec: `docs/superpowers/specs/2026-12-02-raceos-rehaul-design.md` (intent, anti-goals, visual language,
deploy model all carry over unchanged). Project 1 is live at https://raceos-ten.vercel.app (merged, PR #1).

## Intent

Project 2 (history hub, 1950 → today) is split in two, agreed with Kaivalya:

- **2a (this doc): the foundation** — Seasons (calendar + standings), Races archive, Drivers, Constructors,
  Circuits. The pages everything else links to.
- **2b (later, own design):** Records, Stats & leaderboards, Trends, Engines section, Compare drivers, Compare
  circuits, Teammate path, Nations, On this day, and lap times 1996–2024 (Jolpica backfill).

Why split: 2a ships sooner, fans browse through races/drivers anyway, and sessions stay short.

## Goals

- Every season since 1950: calendar, driver + constructor standings, race-by-race points progression.
- Every race since 1950 at the existing `/[year]/[round]` URL: results, qualifying, starting grid, pit stops
  (where the source has them), practice results (where the source has them).
- A page for every driver, constructor and circuit, plus searchable/filterable index pages.
- 2025–26 races keep all Project 1 telemetry views; history adds to the same pages, never forks them.
- Zero cost; static export; Vercel Hobby limits respected.

## Non-goals (2a)

- Everything listed under 2b. No "coming soon" pages for 2b sections.
- Lap-by-lap times / lap charts before 2025.
- Circuit outlines before 2025 (no map source); no hand-drawn maps.
- Runtime API calls by visitors.

## Anti-goals

Parent spec's anti-goals apply. Also: a stats-dump that is a wall of tables with no hierarchy; numbers that
disagree between pages (a driver's win count must match on the driver page, the season page and the races).

## Data source — approaches (Kaivalya picked A)

- **A (chosen): F1DB** (https://github.com/f1db/f1db, CC BY 4.0) for everything in 2a; Jolpica API only for
  lap times in 2b. F1DB ships PostgreSQL/SQLite/CSV/JSON releases after each race weekend, no API key, and
  includes engine and chassis per entrant per season (so the 2b Engines section is real data, not hand-curated).
  Cost: identities must be matched between F1DB and the Project 1 FastF1 tables.
- B (rejected): Jolpica database dump — needs an API key, non-commercial licence, no engine data.
- C (rejected): Jolpica API only — ~a day+ of rate-limited backfill (500 req/h), no engine data.

## Design

### Pipeline

```
F1DB release (Postgres dump, pinned version) ──load──► raceos-db, schema `f1db`
f1db schema + Project 1 tables ──export.py──► web/public/data/** ──► next build ──► vercel deploy --prebuilt
```

- A loader script downloads a **pinned F1DB release** (version recorded in the repo) and loads it into its own
  schema `f1db`, dropped and recreated on each load. Project 1 tables are untouched. The dump is not committed.
- Update after a race weekend: bump the pinned version, reload, export, build, deploy (manual, as Project 1).
- `export.py` gains history output; it stays one command.
- **Identity mapping** (F1DB ids ↔ Project 1 data for 2025+): match races by year + round, drivers by F1DB's
  driver abbreviation/permanent number for that season. Any 2025+ race or driver that fails to match makes the
  export fail loudly (no silent duplicates).
- **Source of truth per field:** F1DB for results, standings, grid, qualifying, pit stops and all career totals
  for every year (so counts agree everywhere); Project 1 data for telemetry views only.

### Pages

| Route | Contents |
|---|---|
| `/[year]` | Season: calendar (round, date, GP, circuit, winner), driver and constructor standings, race-by-race points chart. Replaces the home page's `/#season-YYYY` anchors. |
| `/[year]/[round]` | Weekend hub, every year. Tabs: Results · Qualifying · Grid · Pit stops (if data) · Practice (if data). 2025+ keeps the Project 1 session pages and links. |
| `/drivers` | All drivers A–Z; client-side search; filter by era (decade) and nationality. |
| `/drivers/[slug]` | Career totals (starts, wins, podiums, poles, fastest laps, points, titles), teams by season, season-by-season table, finishing-position chart. |
| `/constructors`, `/constructors/[slug]` | Same pattern; plus engine used each season. |
| `/circuits`, `/circuits/[slug]` | Location, length, layout/type, races held with winners; outline only where Project 1 has one (2025+). |

- Slugs human-readable (`/drivers/ayrton-senna`); builder may use F1DB's own ids if they are already slugs.
- Sub-views of a race are **tabs on one page**, not separate routes, to keep file count down. 2025+ session
  routes from Project 1 stay as they are.
- Navigation: grouped top menu — Seasons · Races · Drivers · Constructors · Circuits (Races = the season
  calendar entry point). Must still scale to 2b's sections.
- Every pre-rendered page gets title/description/OG tags, as Project 1.
- Footer credit: "Historical data: F1DB (CC BY 4.0)" with link.

### Size budget

Rough count: ~77 season pages, ~1,150 race pages, ~900 drivers, ~210 constructors, ~80 circuits ≈ 2.4k new
pages; Project 1's build is 863 pages / 9.3k files / 63 MB compressed. Next export emits ~5 files per page, so
history could add ~12k+ files. **Builder must measure early** (one decade of data), report files and compressed
size against Vercel Hobby limits, and if over, choose a fallback before scaling: e.g. per-entity JSON loaded
client-side from one pre-rendered shell for the long tail (drivers with few starts), or trimming prefetch
files. Kaivalya decides if any shareable page type must become client-loaded.

### Visual

Same palette, Archivo, kerb-stripe tabs, table and chart styles as Project 1. Standings and season tables must
stay readable on a phone (390 px): horizontal scroll inside the table, not the page.

## Decided with Kaivalya

- Split Project 2 into 2a (foundation) and 2b (analysis sections), 2a first.
- Data source A: F1DB for 2a; Jolpica only for 1996–2024 lap times, in 2b.
- One race URL for every year; history and telemetry share `/[year]/[round]`.
- Proposals approved as a whole ("go ahead"): routes above, tabs instead of sub-routes, grouped nav,
  pre-rendered seasons/races/drivers/constructors/circuits, footer credit, same visual language.

## Left to the builder

- Verify F1DB's current release actually covers what this doc assumes (pit stops era, practice results,
  engine per entrant, driver abbreviations); report gaps before building pages on them.
- Exact JSON schemas, file layout and slug format.
- Charts: same approach as Project 1.
- Tests: pytest for the loader/mapping/export on a small fixture (not the full dump), ruff clean; web
  type-check, vitest and build pass. A consistency test: totals on driver pages equal sums over races.

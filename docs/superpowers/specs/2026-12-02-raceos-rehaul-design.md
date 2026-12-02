# RaceOS rehaul — Project 1: foundation + telemetry — design

Date: 2026-12-02 · Status: approved 2026-12-02

## Intent

RaceOS is Kaivalya's F1 analytics project. Today it is a local-only FastAPI + Postgres + Create React App
dashboard over race sessions. The rehaul turns it into:

1. **A portfolio piece** for AI-engineer job applications: it should look finished and professional,
   and show the full pipeline (ingestion → database → analytics/ML → published data → frontend).
2. **A public site F1 fans actually use**: free to visit, fast, shareable links, no login.
3. **A one-stop, data-heavy F1 hub**: a closed space where fans find all the F1 data they need, from
   1950 history to lap-by-lap telemetry.

The rehaul is three projects, built in this order (agreed with Kaivalya), each with its own design + plan:
1. **Foundation + telemetry** (this document): new site, visual language, data pipeline, lap replay,
   lap/strategy/position analysis for 2025–26.
2. **History hub**: everything bigdataf1.com-style (see *Roadmap*).
3. **ML predictor**: real pre-race model (see *Roadmap*).

The headline feature is a **lap replay**: two drivers' laps animated together on a chase camera,
modelled on the DRS Unlocked "Where did Antonelli find those extra 0.52 seconds?" clip
(Qatar GP FP1, ANT vs RUS). A working throwaway prototype of this replay exists (see *Prototype*).

## Goals

- Lap replay for any two drivers' **fastest laps in the same session**, every session of the weekend.
- Telemetry and lap analysis for **2025 + 2026 seasons**, all sessions (FP1–3, sprint quali, sprint, quali, race).
- Race overview with **positions gained/lost** charts.
- A site shell and navigation that can grow to ~15 sections (projects 2 and 3) without redesign.
- Zero hosting cost. Professional, non-template look.

## Non-goals (v1)

- Vertical/phone-clip layout of the replay (planned for later).
- Replaying arbitrary laps (only each driver's fastest lap per session has full telemetry in v1).
- Live / during-session data.
- Seasons before 2025 for telemetry (expandable later; FastF1 position data exists from 2018).
- History hub and ML predictor (projects 2 and 3). No placeholder/"coming soon" pages for them in project 1.
- User accounts, comments, anything server-side at runtime.

## Anti-goals (failure even if it "works")

- Looks AI-generated, templated, or like a default chart library demo.
- **Imitates official F1 / team branding**: no F1 logo or fonts, no driver headshots, no car liveries,
  no copying DRS Unlocked's branding. Team colours as flat colour are fine.
- Replay that feels like a toy: tiny dots on a map, cars that jitter or rubber-band.
- Anything that costs Kaivalya money without him approving it first.

## Constraints

- **FastF1 ≥ 3.9 needs an F1TV Access login** (F1 added auth to its data feed in Oct 2026).
  Kaivalya has a subscription. Login is done by him, in his own terminal:
  `python -m fastf1 auth f1tv --authenticate` (token lasts ~4 days). Credentials never go in the repo,
  `.env`, or any file Claude writes.
- **Protect Kaivalya's F1 account.** Claude may run ingestion/export using the token FastF1 saved after
  *his* login, but: one FastF1 process at a time (no parallel loads), sequential sessions with a pause between
  them, always use the FastF1 cache (never re-download a cached session), stay within FastF1's built-in rate
  limits, never script or automate the login, never read/store/print the token or credentials. If the token
  expires or auth fails, stop and ask him to re-run the login himself. No sharing the account with any other
  tool or service.
- **Existing local database is dropped and rebuilt** from scratch (approved): old 2024 data is not kept;
  schema is recreated from Alembic migrations.
- OpenF1 was considered and rejected (API unreachable from Kaivalya's network at time of writing; non-commercial licence).
- Hosting: Vercel free tier. Everything visitors load is static files in the deploy.
- Stack preferences: Python + FastAPI, pytest green, ruff clean; React frontend.

## Approaches considered

**Hosting / data delivery**
- **Chosen: static export.** Ingest locally into Postgres (as today), then an export script writes JSON files
  the site reads directly. No runtime server → no cold starts, no DB hosting.
- Rejected: FastAPI on Render + Neon Postgres: free tier sleeps (30–50 s first load), ~0.5 GB DB caps data.
- Rejected: on-demand FastF1 per request: minutes per first load, exceeds free memory.

**Frontend framework**
- **Chosen: Next.js (App Router) with `output: 'export'`.** Pre-rendered HTML per race/session/driver page →
  real link previews when fans share, history pages indexable by search engines. Deployed on Vercel.
- Rejected: Vite + React SPA: simpler, but one HTML shell (no per-race previews, poor SEO).
- Rejected: keep Create React App: deprecated.

**Telemetry storage**
- **Chosen (Z): full-resolution telemetry only for each driver's fastest lap per session**, shipped inside
  the Vercel deploy. Estimated ~5–6k lap files, tens of MB compressed.
- Rejected for now (X): Cloudflare R2 for every lap (~1.5–3.5 GB): free ≤10 GB but needs a card on file.
  This is the upgrade path when "replay any lap" is wanted.
- Rejected (Y): GitHub repo + jsDelivr: repo-size limits hit in season 3.

**Replay renderer**
- **Chosen: Canvas 2D**, proven by the prototype. Three.js/WebGL rejected for v1: no visible gain for a
  top-down camera, much more code.

## Design

### Deploy

The data is generated from local Postgres, so Vercel cannot regenerate it. The site is built on Kaivalya's
machine and uploaded with `vercel deploy --prebuilt`; `public/data/` is git-ignored (repo stays small).
Production URL is the free `*.vercel.app` domain. Builder must check the output against Vercel Hobby limits
(deployment file count/size) early, with real data from a few weekends, and report before scaling to two seasons.

Link previews: per-page Open Graph title/description + one shared static preview image (no per-page image
generation in v1).

### Data pipeline

```
F1 live timing ──FastF1 (F1TV auth)──► ingest.py / ingest_season.py ──► Postgres (local)
Postgres ─────────────────────────────► export.py ──► web/public/data/**.json ──► Vercel
```

**Ingestion changes** (`app/ingestion/fastf1_loader.py`, `ingest.py`, `ingest_season.py`):
- Load **every session of a weekend** (use the event's session list; sprint weekends differ).
  `ingest_season.py <year>` ingests all sessions of all rounds; `ingest.py <year> <round> [session]`.
- Store per-lap **position** (FastF1 `Laps.Position`) — new column on `laps` (Alembic migration).
- Store **session results** (grid, finishing/classified position, status, points, best Q times): new
  `results` table (migration).
- Store **circuit info** per session: rotation and corner markers (number, letter, x, y, distance).
  New table or JSON column on `sessions` (builder's choice).
- Store **telemetry only for each driver's fastest lap** in the session (today it stores every lap, which
  would be ~90M rows across two seasons of all sessions).
- Ingestion is idempotent: re-running a session replaces its rows (today `upsert_session` returns the
  existing id but laps would duplicate; fix that).
- Must not crash a whole season on one bad session (keep current per-round try/except, per session).

**Export** (`export.py`, new): writes to the Next.js app's `public/data/`:

| File | Contents |
|---|---|
| `index.json` | seasons → rounds → sessions available (drives all pickers and static page generation) |
| `<year>/<round>/<session>/summary.json` | results, key facts (winner/pole/fastest lap/biggest climber/…), one-line story headline, circuit info |
| `<year>/<round>/<session>/laps.json` | every lap: driver, lap no., time, sectors, compound, tyre age, stint, pit in/out, position, track status, valid |
| `<year>/<round>/<session>/tel/<DRV>.json` | fastest lap, full resolution: t, x, y, distance, speed, throttle, brake, gear, rpm, drs, plus lap number/time |

Session folder slugs: `fp1, fp2, fp3, sq, sprint, q, race`. Round folder: zero-padded round + event slug
(e.g. `24-abu-dhabi`) — builder's call on exact form, but URLs must be human-readable.

JSON should be compact (short keys, rounded numbers, column arrays rather than arrays of objects for
telemetry, as the prototype does). Vercel serves it gzipped.

### Site structure (Next.js)

| Route | Page |
|---|---|
| `/` | Latest race weekend overview + season links |
| `/[year]/[round]` | Weekend hub: sessions list, headline facts |
| `/[year]/[round]/[session]` | **Overview**: stat cards, story headline, results table, position-by-lap chart, grid→finish gained/lost chart (race/sprint) |
| `/[year]/[round]/[session]/replay?a=VER&b=NOR` | **Replay** (headline feature) |
| `/[year]/[round]/[session]/laps` | Lap times: pace chart, best laps, sectors (incl. theoretical best), driver-vs-driver lap delta |
| `/[year]/[round]/[session]/strategy` | Stint timeline (compounds), pit stops, tyre degradation (race/sprint/practice long runs) |

Navigation must be designed for the full site (~15 top-level sections once projects 2–3 land: e.g.
grouped menus), but project 1 only shows sections that exist. Projects 2–3 will add top-level routes such
as `/drivers`, `/records`; project 1 must not claim those paths.

Every page gets proper `<title>`, description and Open Graph tags generated from the data.

### Replay

Behaviour as proven in the prototype (Abu Dhabi 2025 Q, VER vs NOR), to be ported into a React
component that owns a `<canvas>` and a `requestAnimationFrame` loop:

- **Chase camera** centred on the midpoint of the two cars, rotated so travel is "up", zoom eased to fit
  both cars (clamped). Camera position is *locked* to the cars (no positional easing — easing caused
  rubber-banding); only heading and zoom ease.
- **Smooth motion:** each car is placed by *distance driven* (speed-integrated, smooth) along *its own*
  smoothed x/y line (Gaussian, ±4 samples), with Catmull-Rom interpolation. Raw x/y-vs-time is uneven
  (merged position/car-data timestamps) and produced ~57 km/h per-frame speed jumps; this method gives ~2.8.
- **Track:** asphalt + run-off strokes, glowing white edge lines, chequered start/finish. Track width is
  drawn (~11 m); real edges are not in F1 data.
- **Kerbs anchored to official corner markers** (FastF1 circuit info): apex kerb on the inside (±30 m),
  exit kerb on the outside (+50…+120 m). The drawn track centre is offset from the racing line so the
  line runs out-in-out (touches apex kerb, drifts to exit kerb). Kerb *lengths* are estimates.
- **Turn labels**: large boxed "T6" tags (red edge) on the outside of each corner, screen-space so they stay upright.
- **Racing-line trails**: each car leaves a fading 6 s trail in team colour; "Full lines" toggle shows both full laps.
- **Cars**: own top-down car shape in team colour, drawn ~1.7× real size for legibility; code tag beside each.
- **HUD**: top-left gap panel (session, A vs B, lap times + lap numbers, running lap clock, big gap number
  in leader's colour, "VER AHEAD"); bottom-left minimap coloured by faster driver per mini-sector (25),
  with car dots; bottom-right driver cards (speed, gear, throttle bar, brake bar).
- **Below the canvas**: speed traces for both drivers and a delta trace, corner ticks, cursor synced to the
  cars; clicking the chart seeks.
- **Controls**: play/pause (Space), 0.25×/0.5×/1×/2×, scrubber, driver pickers (any two drivers with a
  valid fastest lap in the session). URL reflects the selected drivers.
- **Gap**: time since the leader was at the follower's current (normalised) distance.

Known issues to fix in the real build:
1. **Lap start alignment**: each lap's first sample is at a slightly different point, so at gaps < ~0.1 s the
   car drawn ahead can disagree with the gap readout. Align both laps to the timing line before animating.
2. **Delta spikes in braking zones** from per-driver distance integration (e.g. T6 at Abu Dhabi). Improve the
   distance alignment (e.g. align distance at corner markers) so the delta trace is trustworthy.

### Charts

- Position-by-lap (bump chart, one line per driver, team colours, highlight on hover).
- Grid → finish gained/lost (diverging bars, sorted).
- Lap pace (scatter/line per driver, pit laps and SC/VSC laps marked), best laps, sectors, theoretical best.
- Stint timeline (horizontal bars per driver coloured by compound), degradation per compound.
- Recharts is already a dependency and may be kept for standard charts if it can be styled to the visual
  language below; the replay and minimap are custom canvas.

### Visual language

Approved from a real-data mockup (`.superpowers/brainstorm/281-1796206208/content/overview-refined-v2.html`,
generator `.superpowers/brainstorm/281-1796206208/reference/mock_overview.py` — port the look, not the file).
Direction: **dark and technical with broadcast accents, built from the vocabulary of a race circuit**,
deliberately avoiding current "AI-generated site" tells.

**Palette (from the circuit):**

| Name | Hex | Use |
|---|---|---|
| Tarmac | `#1a1d21` | page background (a warm asphalt grey, not near-black) |
| Pit lane | `#22262b` | raised surfaces, row hover |
| Rule | `#31363c` | 1 px dividers |
| Line paint | `#e8e4da` | primary text, track outlines |
| Gravel | `#8b8f94` | secondary text, axes |
| Kerb red | `#cf2e2e` | logo tag and the active-state kerb stripe only |

Team colours (from FastF1 `TeamColor`) carry all data encoding. Second driver of a team: dashed line.
Gains/losses: muted green `#5cc48a` / muted red `#e0706a`.

**Type:** one family, **Archivo** (variable, `wdth` 62–125), tabular figures everywhere.
- Page titles: `wdth` 125, weight ~850, tight leading (race name is the hero type).
- Section titles: `wdth` 112, weight ~750, sentence case.
- Body/table: `wdth` 100, 400/500.
- Big numeric readouts (gap, speed in the replay HUD): condensed (`wdth` ~75) bold italic, the broadcast accent.
- Self-host the font (no runtime Google Fonts request).

**Signature details:**
- Active session/view tab is underlined with a red/white **kerb stripe**.
- Logo: red italic "RACEOS" tag with slanted ends.
- Each race page leads with the real **circuit outline** (from telemetry) and a **one-sentence story generated
  from data** (e.g. "Verstappen won from pole, 12.6 seconds clear of Piastri. Hülkenberg made up the most
  ground, from 18th on the grid to 9th."). Generated copy must be computed from data, never hand-written per race.
- The replay is the one bold, animated element; every other page is calm and dense.

**Rules (anti-slop):**
- No uppercase tracked micro-labels, no monospace for labels, no "A · B · C" middle-dot meta strings,
  no "→" appended to links/buttons, no eyebrow label above every heading, no numbered 01/02/03 markers
  unless the content is a real sequence.
- No SaaS card grid: data sits in tables, definition lists and charts separated by rules, not in identical
  rounded shadowed cards. No gradient washes.
- Facts are a definition list row (label above value), not big-number stat cards.
- Copy in sentence case, plain verbs, named for fans ("Lap times", not "Telemetry module").
- Left-aligned layout, max content width ~1180 px; body lines ≤ 80 characters.

**Motion (from Kaivalya's GitHub stars):**
- **GSAP**: allowed for one orchestrated moment per page at most (e.g. replay start sequence, charts
  transitioning when the user switches session/driver). Motion answers user actions; no scroll-triggered
  fade-ups on every section. Respect `prefers-reduced-motion`.
- **Lenis** smooth scroll: not used (scroll-jacking hurts long tables).
- **ReactBits** components and **Vanta** 3D backgrounds: not used (templated look, compete with data).

**Quality floor:** responsive to phone widths (replay stacks HUD panels below the canvas), visible keyboard
focus, keyboard replay controls, WCAG AA contrast, labelled controls.

## Prototype

Throwaway prototype (single HTML file with embedded data), built and checked in a browser:
`.superpowers/brainstorm/281-1796206208/content/replay-prototype-v7.html` (git-ignored). It is reference
only; port the techniques, not the file. Source template and FastF1 dump script: `.superpowers/brainstorm/281-1796206208/reference/`.

## Roadmap (later projects — notes, not designed yet)

### Project 2: History hub (Jolpica, 1950 → today)

Data-heavy, bigdataf1.com-style. Jolpica is called only by a local export script (rate limits ~4 req/s,
500/hr), never by visitors. Sections Kaivalya wants:

Calendar · Standings (drivers + constructors, race by race, every season) · Drivers · Constructors ·
Nations · **Engines** · Races archive (results, qualifying, sprint, pit stops, lap times) · Circuits (+ compare
two circuits) · Stats & leaderboards (filterable by era) · Record book · **Trends** (active streaks, droughts,
form) · Compare drivers (two drivers, or one driver's career phases) · Teammate path · On this day.

Known data limits: Jolpica has **no engine supplier data** — Engines needs a hand-curated dataset
(constructor × season → engine) kept in the repo. Lap times exist from 1996, pit stops from 2011.

### Project 3: ML predictor

The current race-outcome model predicts from an in-progress race and, without a saved model, "trains" on the
current standings duplicated 20× with noise. That is not shippable. v1 builds a **real pre-race model**:

- **Question it answers:** before lights out, where will each driver finish?
- **Inputs (all known before the race):** qualifying position/gap to pole, grid position (incl. penalties),
  same-weekend practice long-run pace and short-run pace, driver and team recent form, circuit history.
- **Training data:** Jolpica history (results, grids, qualifying — many seasons) for the result-based features;
  FastF1 practice-pace features only where available (2025+), handled as optional features.
- **Output:** predicted finishing position per driver, plus podium/points probabilities.
- **Evaluation:** time-based split (train on earlier seasons, test on later races; no leakage from the race
  being predicted). Report against simple baselines (grid order; qualifying order). Metrics shown on the site.
- **Site:** per race, "predicted vs actual" table/chart; a model page with metrics, baselines and feature
  importances (SHAP). Predictions are computed at export time, never in the browser.
- **Strategy**: the strategy model is a degradation fit; export fitted coefficients per compound per race and
  compute strategy options in the browser.
- **Lap-time model**: export metrics + feature importances; the interactive form is dropped.
- The FastAPI backend stays in the repo for local exploration; it is no longer what the site uses.


## Decided with Kaivalya

- Portfolio + public fan site; zero cost.
- Static export hosting (A), Next.js static (A), fastest-lap-only telemetry (Z).
- 2025 + 2026 seasons, all sessions; expand later.
- Data-heavy one-stop F1 hub; split into three projects built in order: foundation + telemetry → history hub
  (incl. Trends, Records, Engines) → ML predictor.
- Visual direction: dark/technical + broadcast accents, refined to circuit palette, Archivo, kerb-stripe
  details and anti-slop rules (approved from real-data mockup). GSAP sparingly; no Lenis/ReactBits/Vanta.
- Replay like the DRS Unlocked clip: chase camera, kerbs at real corner locations, readable turn numbers,
  racing-line trails, smooth motion (no rubber-banding).
- Positions gained/lost charts.
- Vertical layout later.
- Pre-race ML predictor (option A, project 3), trained on Jolpica history + available practice pace.
- Claude may run ingestion with the saved token, protecting the account as above.
- Drop and rebuild the local database.

## Left to the builder

- Exact JSON schemas and file slugs (within the constraints above).
- Chart library choice for standard charts (keep Recharts or replace) as long as it meets the visual language.
- Where circuit info lives in Postgres.
- How to keep the Next.js build fast with thousands of static pages (e.g. which pages are pre-rendered vs
  client-loaded from `index.json`).
- Testing: pytest for ingestion/export (on a small fixture, not live FastF1), ruff clean; frontend type-check
  and build must pass.

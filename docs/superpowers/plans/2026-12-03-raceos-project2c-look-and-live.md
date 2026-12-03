# RaceOS 2c: new look, Live landing page, Hopium calculator — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the whole site in the "Pit wall" look with team colours, flags and badges, replace the home page with a Live race-weekend dashboard, and add a current-season Hopium calculator.

**Architecture:** The Python history export adds the few facts the new UI needs (country codes, UTC session times, circuit coordinates, sprint weekends, each driver's team in the standings). Pure TypeScript modules hold the logic (team styles, next session, weather parsing, Hopium ranges and scenarios) with vitest tests; pages stay static-exported, and only three small client components run in the browser (countdown + local times, weather, Hopium scenario builder).

**Tech Stack:** Python 3.12 + pandas (export), Next.js 16.4 static export, React 19, vitest, `flag-icons` 7.6 (MIT, dev dependency, SVGs copied at build), Open-Meteo forecast API (browser only).

**Spec:** `docs/superpowers/specs/2026-12-03-raceos-project2c-look-and-live-design.md` (parent: `docs/superpowers/specs/2026-12-02-raceos-rehaul-design.md`)

## Global Constraints

- Static export only: no server, no API keys. The only external call is Open-Meteo, from the browser.
- No official logos or branding: team marks are colour-and-code badges; unknown teams get a neutral grey stripe and a code from the first three letters of the name.
- Flags are self-hosted SVGs, only for countries F1DB uses, via `f1db.country.alpha2_code`; no flag CDN, no flag emoji.
- Session times are UTC in the data and formatted in the visitor's timezone in the browser (`Intl.DateTimeFormat`, no timezone option).
- Hopium is current season only (newest F1DB season). 2026 points: race 25-18-15-12-10-8-6-4-2-1, sprint 8-7-6-5-4-3-2-1, no fastest-lap point; constructors 43 per race, 15 per sprint. Ties show "countback", never resolved.
- Vercel Hobby: under 15,000 files and 100 MB tgz (now 8,209 files, 55.9 MB).
- 390 px: Live columns stack, tables scroll inside their box, the page never scrolls sideways.
- Footer keeps the F1DB credit and adds "Weather: Open-Meteo (CC BY 4.0)" linking https://open-meteo.com/.
- Plain `<a>` links only (no `next/link`); RSC payload stripping stays.
- Pit-wall palette: background `#0b0d10`, panel `#13161b`, panel border `#1f242b`, row rule `#1c2026`, text `#e9e6df`, muted `#8a8f98`, accent red `#e10600`.

## Review Focus

1. The visitor's clock is past every session of the newest season but F1DB still marks the final race unrun (e.g. 7 Dec 2026, before an F1DB bump): Live shows the off-season view, not a negative countdown. → test in Task 4 (`nextSession` returns null).
2. A session is under way (FP1 started 20 minutes ago): the countdown targets the next session and the list marks the current one "Live now", never a countdown to the past. → test in Task 4.
3. Open-Meteo is unreachable or the race is more than 16 days out: the weather card says so; the rest of the page renders. → test in Task 4 (`forecastWindow`).
4. A historic team or country with no colour entry / no alpha-2 code (e.g. "West Germany", "Kurtis Kraft"): grey stripe, generated code, no broken image. → tests in Task 2.
5. Hopium with two equal points totals (Red Bull and McLaren both 456): both show the shared range and "countback", the scenario builder says "Level … countback decides" on a tie. → test in Task 5.

---

### Task 1: Export the facts the new UI needs

**Files:**
- Modify: `app/history/build.py`, `app/history/export.py`
- Test: `tests/test_history_build.py`

**Interfaces:**
- Produces in `seasons/<y>.json` calendar rows: `cc: str | null` (lower-case alpha-2 of the circuit's country), `lat: float`, `lng: float`, `sprint: bool`, `sessions: [{"kind": "fp1"|"fp2"|"fp3"|"sq"|"sprint"|"q"|"race", "start": "YYYY-MM-DDTHH:MM:00Z"}]` (only sessions with both date and time, in time order).
- Produces in `seasons/<y>.json` driver standing rows: `team: str | null` (constructor id of the driver's last race-result row that season).
- Produces in `drivers.json`, `constructors.json`, `circuits.json` rows and in detail JSON: `cc: str | null`.
- Produces `build.session_times(race: dict) -> list[dict]` and `build.alpha2(country: dict) -> str | None`.

- [ ] **Step 1: Write failing tests** in `tests/test_history_build.py`:
  - `test_session_times_orders_and_skips_missing`: race dict with `free_practice_1_date=date(2026,12,4)`, `free_practice_1_time="09:30"`, `qualifying_date=date(2026,12,5)`, `qualifying_time="14:00"`, `date=date(2026,12,6)`, `time="13:00"`, `sprint_race_date=None` → `[{"kind":"fp1","start":"2026-12-04T09:30:00Z"},{"kind":"q","start":"2026-12-05T14:00:00Z"},{"kind":"race","start":"2026-12-06T13:00:00Z"}]`; a session with a date but no time is left out.
  - `test_alpha2_lowercases_and_handles_missing`: `alpha2({"alpha2_code":"AE"}) == "ae"`, `alpha2({"alpha2_code":None}) is None`.
  - `test_season_payload_carries_team_per_driver`: two result rows for one driver (rounds 1 and 2, constructors `a` then `b`) → standing row `team == "b"`.
- [ ] **Step 2:** Run `.venv/Scripts/pytest tests/test_history_build.py -q`. Expected: 3 new failures (ImportError / KeyError).
- [ ] **Step 3: Implement.** Column pairs for `session_times`: fp1 `free_practice_1_*`, fp2 `free_practice_2_*`, fp3 `free_practice_3_*`, sq `sprint_qualifying_*`, sprint `sprint_race_*`, q `qualifying_*`, race `date`/`time`. `season_payload` takes the team from the `race_results` it already receives. In `export.py` select `r.*` plus circuit `latitude`, `longitude`, `country_id`; add `cc` via the `country` map it already builds.
- [ ] **Step 4:** Run `.venv/Scripts/pytest -q` then `.venv/Scripts/python export.py --out web/public/data`. Expected: all pass; history counts unchanged (races 1172, seasons 77, drivers 921, constructors 187, circuits 78); `web/data/history/seasons/2026.json` round 23 has 5 sessions starting `2026-12-04T09:30:00Z` and `cc == "ae"`.
- [ ] **Step 5: Commit** `feat(history): export country codes, session times, coordinates and standings teams`.

### Task 2: Pit-wall foundation: palette, team styles, flags, badges, navigation

**Files:**
- Create: `web/lib/teams.ts`, `web/lib/teams.test.ts`, `web/components/Flag.tsx`, `web/components/TeamBadge.tsx`, `web/scripts/copy-flags.mjs`
- Modify: `web/package.json` (add `flag-icons` devDependency; `"prebuild": "node scripts/copy-flags.mjs"`), `web/app/globals.css` (`:root` tokens and base rules), `web/components/SiteHeader.tsx` (deleted, replaced by `web/components/SideNav.tsx`), `web/app/layout.tsx` (grid layout, footer), `web/lib/history.ts` (types gain `cc`, `team`, `sessions`, `lat`, `lng`, `sprint`), `.gitignore` (`web/public/flags/`)

**Interfaces:**
- Produces `teamStyle(id: string | null | undefined, name?: string): { color: string; text: string; code: string }` — `text` is `#000` or `#fff`, whichever reads on `color`.
- Produces `<Flag cc={string | null} title={string} />` → `<img src="/flags/<cc>.svg" width=18 height=13 alt="" title>`; renders nothing when `cc` is null.
- Produces `<TeamBadge id={string | null} />` → `<span className="badge" style={{background, color}}>CODE</span>`.
- Produces CSS classes `.stripe` (3 px team-colour cell: `style={{background: teamStyle(id).color}}`), `.badge`, `.panel`, `.k` (small uppercase label).

- [ ] **Step 1: Write failing tests** in `web/lib/teams.test.ts`:
  - `teamStyle("mercedes")` → `{ color: "#27F4D2", text: "#000", code: "MER" }`.
  - `teamStyle("ferrari").code === "FER"` and `.text === "#fff"`.
  - `teamStyle("kurtis-kraft", "Kurtis Kraft")` → `{ color: "#5a5f66", code: "KUR" }` (grey fallback).
  - `teamStyle(null)` → grey, code `""`.
- [ ] **Step 2:** `cd web && npx vitest run lib/teams.test.ts`. Expected: FAIL (module not found).
- [ ] **Step 3: Implement `teams.ts`.** Table keyed by F1DB constructor id. 2026 grid: mercedes `#27F4D2`, ferrari `#E8002D`, red-bull `#3671C6`, mclaren `#FF8000`, aston-martin `#229971`, alpine `#0093CC`, williams `#64C4FF`, racing-bulls `#6692FF`, haas `#B6BABD`, audi/sauber `#52E252`, cadillac `#C0C0C0` (check ids against `constructors.json`; ledger any that differ). Historic: lotus, brabham, tyrrell, march, ligier, benetton, jordan, toyota, renault, honda, brawn, bmw-sauber, force-india, racing-point, alphatauri, toro-rosso, cooper, brm, vanwall, maserati, alfa-romeo, matra — builder picks the hexes and codes. `text` by relative luminance > 0.5 → `#000`.
- [ ] **Step 4: Flags.** `npm i -D flag-icons@7.6.0`. `scripts/copy-flags.mjs`: read every `cc` in `data/history/{drivers,constructors,circuits}.json`, copy `node_modules/flag-icons/flags/4x3/<cc>.svg` to `public/flags/<cc>.svg`, skip codes with no file (print them), print the count.
- [ ] **Step 5: Sidebar navigation and palette.** Replace the top header with a left sidebar (`SiteHeader.tsx` → `SideNav.tsx`; layout becomes a two-column grid: `210px 1fr` on wide screens, sidebar `position: sticky; top: 0; height: 100vh`). Items: logo block, `Live` (`/`), `Season` (`/<latest>/`), `Hopium` (`/hopium/`), heading `History` with Drivers, Constructors, Circuits, All seasons (`/<latest>/#seasons`) always listed. The current item gets a 3 px accent bar on its left; pass the section as a `data-section` on `<main>` matched by CSS, or compute from a prop — builder's call. ≤ 820 px: a slim top bar (logo + `<details>` "Menu" opening the same list); no sideways page scroll. `.wrap` max width drops so content fits beside the sidebar (1180 → about 1120 inside the remaining space). Replace the `:root` tokens with the Pit-wall palette (Global Constraints). Footer adds the Open-Meteo credit.
- [ ] **Step 6:** `npx vitest run && npx eslint app components lib && npm run typecheck && npm run build`. Expected: all green; build prints the flag count (≈ 60–80) with no missing-file list for current-grid countries; `out/flags/it.svg` exists.
- [ ] **Step 7: Browser check** at 1440 and 390 px on `/1988/`: new palette, sidebar sticky while scrolling at 1440, Menu opens at 390, no sideways page scroll. **Commit** `feat(web): pit-wall palette, team styles, flags, badges and sidebar navigation`.

### Task 3: Apply the treatment site-wide

**Files:**
- Modify: `web/app/[year]/page.tsx`, `web/components/RaceTabs.tsx`, `web/components/DriverFilter.tsx`, `web/app/drivers/[id]/page.tsx`, `web/app/constructors/[id]/page.tsx`, `web/app/circuits/page.tsx`, `web/app/circuits/[id]/page.tsx`, `web/components/charts/PointsProgression.tsx`, `web/app/globals.css`
- Test: `web/lib/history.test.ts`

**Interfaces:**
- Consumes `teamStyle`, `<Flag>`, `<TeamBadge>`, `.stripe` (Task 2); `team`, `cc` fields (Task 1).
- Produces `seriesColour(team: string | null, index: number): string` in `web/lib/teams.ts` — team colour, but the second driver of the same team gets the colour at 60 % opacity (`color-mix`) so teammates differ.

- [ ] **Step 1: Failing test:** `seriesColour("mercedes", 0) === "#27F4D2"`; `seriesColour("mercedes", 1)` contains `color-mix` and `#27F4D2`; `seriesColour(null, 0)` is the grey fallback.
- [ ] **Step 2:** Run it; expected FAIL.
- [ ] **Step 3: Implement** `seriesColour`, then apply: every row naming a driver gets a team `.stripe` cell first and a `<Flag>` before the name; every row naming a constructor gets the stripe and a `<TeamBadge>`; circuits get the country flag. Season standings use `d.team`; race tabs use each row's `constructor`; driver index uses `cc` (team column not needed). PointsProgression lines use `seriesColour(team, nth-of-team)`. Season calendar marks rounds with telemetry (`findRound(year, slug)` has sessions) with a small "Replay" tag.
- [ ] **Step 4:** Full web suite, lint, typecheck, build. Then the link scan (`out/**/index.html`, every internal href resolves) and `find out -type f | wc -l`. Expected: green; 0 broken links; under 15,000 files.
- [ ] **Step 5: Browser check** `/2026/`, `/2026/22-qatar/#results`, `/drivers/`, `/constructors/ferrari/`, `/circuits/` at 1440 px and `/2026/` at 390 px; 0 console errors. **Commit** `feat(web): team colours, flags and badges across every table`.

### Task 4: Live landing page

**Files:**
- Create: `web/lib/live.ts`, `web/lib/live.test.ts`, `web/components/Countdown.tsx` (client), `web/components/Weather.tsx` (client)
- Modify: `web/app/page.tsx` (replaced), `web/app/globals.css`

**Interfaces:**
- Consumes Task 1 calendar `sessions`, `lat`, `lng`, `cc`; Task 2 components.
- Produces in `live.ts`:
  - `type Sess = { kind: string; start: string }`, session length constant `SESSION_MIN = { fp1: 60, fp2: 60, fp3: 60, sq: 45, sprint: 60, q: 60, race: 120 }`.
  - `nextSession(rounds: { round: number; sessions: Sess[] }[], now: Date): { round: number; index: number; live: boolean } | null` — the first session whose end (start + `SESSION_MIN`) is after `now`; `live` when `now >= start`; `null` when none.
  - `forecastWindow(raceDay: string, now: Date): { ok: true } | { ok: false; from: string }` — ok when race day ≤ now + 15 days; else `from` = race day − 15 days (`YYYY-MM-DD`).
  - `parseForecast(json: unknown, days: string[]): { day: string; max: number; rain: number; wind: number; code: number }[]` — from Open-Meteo `daily` arrays; days missing from the response are dropped.
- Open-Meteo request: `https://api.open-meteo.com/v1/forecast?latitude=<lat>&longitude=<lng>&daily=temperature_2m_max,precipitation_probability_max,wind_speed_10m_max,weather_code&timezone=auto&start_date=<first session day>&end_date=<race day>`.

- [ ] **Step 1: Failing tests** in `web/lib/live.test.ts` (Abu Dhabi round 23 sessions from Task 1):
  - now `2026-12-03T12:00Z` → `{ round: 23, index: 0, live: false }`.
  - now `2026-12-04T09:50Z` (FP1 running) → `{ round: 23, index: 0, live: true }`.
  - now `2026-12-04T10:31Z` → `index: 1, live: false`.
  - now `2026-12-07T00:00Z` → `null`.
  - `forecastWindow("2026-12-06", new Date("2026-12-03"))` → `{ ok: true }`; `forecastWindow("2027-03-15", new Date("2026-12-03"))` → `{ ok: false, from: "2027-02-28" }`.
  - `parseForecast` with a two-day `daily` object returns two rows with the right numbers; with `{}` returns `[]`.
- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3: Implement `live.ts`**, then the page (layout 2 of `landing.html`): left column — next-weekend panel (flag, "Round N · circuit", GP name, `<Countdown>` which renders days/hrs/min/sec to the next session and the session list with `Intl` weekday + time in the visitor's zone, "Live now" on a running session; ticks once a second), `<Weather>` panel (calls Open-Meteo once on mount; loading / unavailable / "Forecast from <date>" states), Hopium teaser (Task 5's `liveBattles`; until Task 5 lands, leave the slot out). Right column — drivers top 5 and constructors top 5 of the newest season with stripes, flags, badges, links to `/<year>/`. Off-season (`nextSession` null): left column shows the last run race's podium and "The <year+1> calendar isn't out yet". Server render uses UTC text so the static HTML is sensible before hydration; the client replaces it (`suppressHydrationWarning` on the time spans only).
- [ ] **Step 4:** Suite, lint, typecheck, build.
- [ ] **Step 5: Browser check** `/` at 1440 and 390 px: countdown ticks, times show in the browser's zone (Playwright `timezoneId` not needed — compare one time against `new Date(start).toLocaleString()`), weather loads three days for Abu Dhabi, 0 console errors. The off-season view is covered by the `nextSession` → `null` test only (a static page can't fake the clock); ledger that. **Commit** `feat(web): Live landing page with countdown, local session times, weather and standings`.

### Task 5: Hopium calculator

**Files:**
- Create: `web/lib/hopium.ts`, `web/lib/hopium.test.ts`, `web/app/hopium/page.tsx`, `web/components/HopiumScenario.tsx` (client)
- Modify: `web/app/page.tsx` (teaser), `web/app/globals.css`

**Interfaces:**
- Produces in `hopium.ts`:
  - `RACE_PTS = [25,18,15,12,10,8,6,4,2,1]`, `SPRINT_PTS = [8,7,6,5,4,3,2,1]`.
  - `maxLeft(rounds: { run: boolean; sprint: boolean }[], perCar: 1 | 2): number` — drivers 25 (+8 sprint) per unrun round; constructors 43 (+15).
  - `type Entry = { id: string; pts: number }`; `ranges(entries: Entry[], left: number): { id: string; best: number; worst: number; countback: boolean }[]` — best = 1 + #others with `pts > mine + left`; worst = 1 + #others with `pts + left >= mine` (others ≠ me); `countback` when another entry has exactly the same points.
    `// ponytail: treats every rival as able to score the maximum at once (two cars can't both win); exact per-race enumeration if the over-approximation misleads near the end.`
  - `liveBattles(r: ReturnType<typeof ranges>): string[][]` — groups of ids whose `[best, worst]` intervals overlap, only groups of 2+, ordered by best position.
  - `scenario(base: Entry[], picks: Record<string, (number | null)[]>, sprintPicks?: Record<string, (number | null)[]>): Entry[]` — positions → points with `RACE_PTS`/`SPRINT_PTS` (null or > 10 → 0), added to base, sorted by points.
- Page `/hopium/`: Drivers | Constructors tabs (hash `#drivers` / `#constructors`, same pattern as `RaceTabs`), left panel = each entry with stripe and a tag: "Champion" (best = worst = 1), "P{n} locked" (best = worst), "P{best}–P{worst} fight" for a live battle, greyed otherwise; right panel = `<HopiumScenario>` for a chosen battle (select of `liveBattles`), one row per car per unrun round (constructors: both drivers of each team from standings `team`), verdict line "X P{n} · a to b" or "Level on N: countback decides". Off-season: final standings with "Final" tags, no scenario panel.

- [ ] **Step 1: Failing tests** (2026 before Abu Dhabi, one unrun non-sprint round):
  - `maxLeft([{run:true,sprint:false},{run:false,sprint:false}], 1) === 25`; with `sprint:true` on the unrun round `=== 33`; `perCar 2` non-sprint `=== 43`.
  - Constructors `ranges` for Mercedes 709, Ferrari 531, Red Bull 456, McLaren 456, Racing Bulls 116 with `left 43`: Mercedes `best 1 worst 1`; Ferrari `best 2 worst 2`; Red Bull and McLaren `best 3 worst 4`, `countback true`; Racing Bulls `best 5`.
  - `liveBattles` of that → `[["red-bull","mclaren"]]` (order by best, then input order).
  - Drivers: Antonelli 427, Verstappen 316, `left 25` → Antonelli `best 1 worst 1`; Verstappen `best 2`.
  - `scenario` Red Bull/McLaren base 456 each, picks `{ "red-bull": [1, 8], mclaren: [2, 4] }` → Red Bull 485 (25+4), McLaren 486 (18+12) → McLaren first; picks giving equal totals → equal points (the page shows the countback text).
- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3: Implement** `hopium.ts`, the page, `HopiumScenario`, and the Live teaser (first `liveBattles` group of drivers, else constructors: "P3 in constructors: Red Bull and McLaren level on 456 → Open calculator").
- [ ] **Step 4:** Suite, lint, typecheck, build.
- [ ] **Step 5: Browser check** `/hopium/#constructors`: Red Bull/McLaren fight shown; changing a select updates the verdict; `/hopium/#drivers` shows Antonelli champion; 390 px no page overflow; 0 console errors. **Commit** `feat(web): Hopium calculator for the current season`.

### Task 6: Whole-site check and preview

**Files:** none new (fixes only, each with a ledger ruling).

- [ ] **Step 1:** `.venv/Scripts/pytest -q`, `.venv/Scripts/ruff check .`, `cd web && npm test && npx eslint app components lib && npm run typecheck && npm run build`. Expected: all green.
- [ ] **Step 2:** Link scan of all `out/**/index.html`: 0 broken internal links (including `/hopium/` and `/flags/*.svg` image srcs). File count < 15,000; tgz < 100 MB.
- [ ] **Step 3:** Browser pass, 1440 and 390 px, 0 console errors: `/`, `/hopium/`, `/2026/`, `/1988/`, `/2026/22-qatar/`, `/2026/22-qatar/race/replay/`, `/drivers/ayrton-senna/`, `/constructors/ferrari/`, `/circuits/monza/`.
- [ ] **Step 4:** Final whole-branch review (one fresh reviewer on the most capable model, as for 2a), one fix pass, then preview deploy (`web/out` → `.vercel/output/static`, `vercel deploy --prebuilt --archive=tgz`). Production and merge only on Kaivalya's word.

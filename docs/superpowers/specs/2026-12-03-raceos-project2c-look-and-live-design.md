# RaceOS Project 2c: new look, Live landing page, Hopium calculator

Date: 2026-12-03 · Branch: continues on `rehaul/project2a` (2a is not live yet; Kaivalya chose "do the changes first, make it live later").

## Why

Kaivalya's words: the site "looks bad", the palette "gives off slop vibes", navigation is weak. He wants a fan-hub feel: team colours, country flags, team marks, better navigation (bigdataf1.com as a reference), and a landing page about the next race weekend. Plus a new tool, the Hopium calculator: how a driver (or team) can still win, given rivals' points.

## Decisions taken with Kaivalya (mockups in `.superpowers/brainstorm/4886-1796287180/content/`)

- **Look: A, "Pit wall"** (`style.html`). Near-black, dense timing-screen feel; team colour as a thin left stripe on rows plus a small colour-and-code badge ("MER", "FER"); red RACEOS logo block; everything else calm so team colours carry the colour.
- **Navigation: a left sidebar** (Kaivalya, after the mockups: "instead of top navbar I want it on the left side"). Fixed, about 210 px wide, full height: RACEOS logo block at the top, then `Live`, `Season`, `Hopium`, then a `History` group always open beneath it (Drivers, Constructors, Circuits, All seasons). The current page is marked with a red bar on its left edge. Content sits to the right of it. My call for phones (≤ 820 px): the sidebar becomes a slim top bar with the logo and a "Menu" button that opens the same list.
- **Landing (`/`) = Live, layout 2** (`landing.html`): two columns. Left: next weekend card (flag, round, name, countdown, every session in the visitor's timezone), weather, a Hopium teaser. Right: drivers' top 5 and constructors' top 5 with team stripes, flags, badges.
- **Hopium calculator** (`hopium.html`), **current season only**. Drivers / Constructors tabs. Left: each entry's still-possible finishing range (Champion, "P2 locked", "P3 fight", greyed when nothing is left to fight for). Right: a scenario builder for a live battle: set finishing positions for the cars involved in the remaining race(s) and see who ends ahead. In the off-season it shows the final verdict.

## Calls I made (Kaivalya may overrule)

- **Team marks are colour-and-code badges, not real logos**, as in the mockups he picked; the rehaul spec ruled out official branding (trademark, "looks official").
- **Team colours:** a hand-kept table in the repo keyed by F1DB constructor id (current teams plus the well-known historic ones: Lotus, Brabham, Tyrrell, Williams eras …). Unknown teams fall back to a neutral grey stripe and a code from the first three letters.
- **Flags:** self-hosted SVGs (from the MIT `flag-icons` set), only the countries F1DB uses, mapped through `f1db.country.alpha2_code`. No requests to a flag CDN; Windows does not render flag emoji.
- **Session times:** F1DB's race table has UTC date and time for FP1–3, sprint qualifying, sprint, qualifying and race. Exported into the static JSON; the visitor's browser formats them in its own timezone (`Intl`). The countdown targets the next session that has not started, also decided in the browser, so the page stays right between deploys.
- **Weather:** Open-Meteo forecast API, called from the browser with the circuit's latitude/longitude from F1DB (no key, free). Daily high, rain chance, wind for each weekend day. Beyond its 16-day range the card says when the forecast will appear. If the call fails, the card says so; nothing else breaks.
- **Off-season** (no unrun race left in the newest F1DB season): the Live page shows the last race's podium and the final standings, and "The 2027 calendar isn't out yet".
- **Hopium maths:** points per remaining race from the season's actual points system; 2026: race 25-18-15-12-10-8-6-4-2-1, sprint 8-7-6-5-4-3-2-1, no fastest-lap point. Max still available = sum over unrun rounds (sprint weekends add the sprint). Best possible position = 1 + entries that are already out of reach above; worst = 1 + entries that can still reach or pass. Ties are flagged "countback" rather than resolved. Constructors use two cars' points (43 per race, 15 per sprint).
- **The old home page list of 2025–26 telemetry rounds goes away.** Season pages already list every round; they gain a mark on rounds that have telemetry and replay.
- **Site-wide restyle:** every table that names a driver or constructor gets the stripe, flag and badge treatment; the palette tokens in `globals.css` change to the Pit-wall ones. Charts keep working; their series colours switch to team colours where a series is a driver or team.

## Not in this project

- Hopium for past seasons (Kaivalya chose current season only).
- Real team logos, driver photos.
- 2b content (records, stats, compare, …) and the ML predictor (Project 3).

## Constraints

- Static export stays: no server, no API keys. Only the two browser calls above (Open-Meteo; nothing else external).
- Vercel Hobby limits still apply: under 15,000 files, under 100 MB (currently 8,209 files, 55.9 MB).
- Phone width (390 px): the two Live columns stack, tables scroll inside their box, nav scrolls.
- F1DB credit stays in the footer; add Open-Meteo's attribution (CC BY 4.0) next to it.

## Left to the builder

Exact colour hexes per team, the font pairing within the Pit-wall look, the countdown's tick rate, the badge codes for historic teams.

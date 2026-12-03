# RaceOS Project 2b-2: Head to head, Teammate path, Compare circuits, Engines

Date: 2026-12-03 · Approved by Kaivalya ("A, write the plan and start building"). Follows 2b-1 (Stats, live).

## What gets built

1. **Head to head** `/head-to-head/?a=&b=` — pick any two drivers. Careers side by side (starts, wins, podiums,
   poles, titles, race points). In races they both started: who finished ahead and who qualified ahead, overall and
   as teammates (same team, same race), plus the list of those races. Defaults: Hamilton vs Verstappen.
2. **Teammate path** `/teammate-path/?a=&b=` (Kaivalya chose option A) — the shortest chain of teammates linking any
   two drivers ("six degrees of F1"), each link labelled with the team and first season they shared. Defaults:
   Fangio → Verstappen. If no chain exists, the page says so.
3. **Compare circuits** `/compare-circuits/?a=&b=` — two circuits side by side: place, length, corners, type,
   direction, Grands Prix held (first–last), top three winning drivers and teams, how often the pole-sitter won.
   Circuit pages get a "Compare with another circuit" link.
4. **Engines** `/engines/` and `/engines/<id>/` — every engine maker: seasons, teams supplied, wins, poles,
   constructors' titles, drivers' titles; the page lists each season with its teams, wins and titles.

Sidebar: Head to head, Teammate path, Compare circuits join the Stats group; Engines joins History.

## Calls made (Kaivalya may overrule)

- Teammates = two drivers who started the same Grand Prix for the same team (race results, not entry lists).
- "Finished ahead": both classified → better position; only one classified → that one; neither → no score.
  "Qualified ahead" uses F1DB's qualifying position. Grands Prix only, no sprints, as in 2b-1.
- A shared drive counts once, at the driver's best result in that race (as 2a's career totals).
- Engine wins/poles count races; constructors' titles from F1DB standings by engine; a drivers' title goes to the
  engine the champion raced with most that season. Totals are tested against F1DB's own engine totals.
- Browser pages fetch small shipped files: one per driver for Head to head (~921 files, ~1 MB total), one
  teammate graph, one people list, one circuits file. Engines pages are static.

## Constraints

Static export, no server. Vercel Hobby: under 15,000 files (now ~8,320; this adds ~1,000).

## Not in 2b-2

Lap times 1996–2024 (2b-3); ML predictor (Project 3).

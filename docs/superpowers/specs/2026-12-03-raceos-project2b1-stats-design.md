# RaceOS Project 2b-1: Records, Leaderboards, Trends, Nations, On this day

Date: 2026-12-03 · Approved by Kaivalya in conversation ("yes, write the plan and start building").

## Why

Project 2 promised a data-heavy, bigdataf1-style history hub. 2a shipped the browsing pages (seasons, races, drivers,
constructors, circuits); 2b-1 adds the analysis pages fans come back for. 2b was split three ways: 2b-1 (this),
2b-2 (Head to head, Teammate path, Compare circuits, Engines), 2b-3 (1996–2024 lap times, skipped for now).

## What gets built

A new **Stats** group in the sidebar, under History: Records, Leaderboards, Trends, Nations, On this day.

1. **Records** `/records/` — the all-time record book, top 10 per record, each row links to the driver/team.
   Drivers: most titles, wins, poles, podiums, fastest laps, starts, championship points; youngest and oldest
   winner, pole-sitter and starter; longest winning streak; most wins in a season; best win rate (≥ 20 starts);
   win from furthest back on the grid. Teams: titles, wins, poles, podiums, 1-2 finishes, championship points,
   most wins in a season, longest winning streak.
2. **Leaderboards** `/stats/` — one ranking table, Drivers or Teams, ranked by wins, poles, podiums, championship
   points, starts, fastest laps, titles or win %. Era filter: from–to year, decade buttons, "All time". Re-ranked
   in the browser from one shipped file of per-season lines.
3. **Trends** `/trends/` — current grid (drivers and teams in the newest run race): streaks still running (races
   in a row in the points, on the podium, finished), droughts (races since last win, podium, pole, with the race),
   form (average points over the last 5 races against the season average; hot/cold).
4. **Nations** `/nations/` and `/nations/<country-id>/` — every country with drivers: flag, number of drivers,
   wins, titles. Country page: its drivers, its teams, and home wins (races in that country won by one of its
   drivers).
5. **On this day** `/on-this-day/` — races held on the date (with winner), birthdays, first wins and title-deciding
   races. Opens on the visitor's today; a date picker switches day. One shipped file, filtered in the browser.

## Calls made (Kaivalya may overrule)

- Source is F1DB only (already loaded); no Jolpica.
- Counting follows 2a's `career_totals` (tested against F1DB's totals). Race results only for wins, poles,
  podiums, starts, fastest laps; **points are championship points** from F1DB's season standings (dropped scores
  removed, sprints included, no constructors' points before 1958), labelled "Championship points".
- Streaks and droughts count Grands Prix the driver/team entered (races they skipped don't break or extend a
  streak); sprints don't count.
- Win rate in Leaderboards needs ≥ 10 starts in the chosen years.
- Trends, Records and Nations are fixed at build time (like Hopium): fresh after the post-race rebuild.

## Constraints

Static export, no server, no keys. Vercel Hobby: under 15,000 files and 100 MB (now 8,266 files, 58 MB); this adds
~110 pages and two shipped JSON files under ~300 KB each. Phone width 390 px works (tables scroll in their box).

## Not in 2b-1

Head to head, Teammate path, Compare circuits, Engines (2b-2); lap times 1996–2024 (2b-3); ML predictor (Project 3).

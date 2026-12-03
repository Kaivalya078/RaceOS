// Hopium: who can still finish where in the current season, and what a set of results would do.
// 2026 points: race top ten, sprint top eight, no fastest-lap point.
export const RACE_PTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1];
export const SPRINT_PTS = [8, 7, 6, 5, 4, 3, 2, 1];

/** Points still available to one driver (perCar 1) or one team's two cars (perCar 2). */
export function maxLeft(rounds: { run: boolean; sprint: boolean }[], perCar: 1 | 2): number {
  const race = perCar === 1 ? RACE_PTS[0] : RACE_PTS[0] + RACE_PTS[1];
  const sprint = perCar === 1 ? SPRINT_PTS[0] : SPRINT_PTS[0] + SPRINT_PTS[1];
  return rounds.filter((r) => !r.run).reduce((n, r) => n + race + (r.sprint ? sprint : 0), 0);
}

export type Entry = { id: string; pts: number };
export type Range = { id: string; best: number; worst: number; countback: boolean };

// ponytail: treats every rival as able to score the maximum at once (two cars can't both win); per-race
// enumeration if the over-approximation misleads in the final rounds.
/** Best and worst championship position each entry can still reach with `left` points available to everyone. */
export function ranges(entries: Entry[], left: number): Range[] {
  return entries.map((e) => {
    const others = entries.filter((o) => o.id !== e.id);
    return {
      id: e.id,
      best: 1 + others.filter((o) => o.pts > e.pts + left).length,
      worst: 1 + others.filter((o) => o.pts + left >= e.pts).length,
      countback: others.some((o) => o.pts === e.pts),
    };
  });
}

/** Groups (2+) of entries whose possible positions overlap: the fights still on, best position first. */
export function liveBattles(rs: Range[]): string[][] {
  const open = rs.filter((r) => r.best < r.worst).sort((a, b) => a.best - b.best);
  const groups: { ids: string[]; to: number }[] = [];
  for (const r of open) {
    const g = groups.at(-1);
    if (g && r.best <= g.to) { g.ids.push(r.id); g.to = Math.max(g.to, r.worst); }
    else groups.push({ ids: [r.id], to: r.worst });
  }
  return groups.filter((g) => g.ids.length > 1).map((g) => g.ids);
}

const score = (table: number[], pos: number | null) => (pos != null && pos >= 1 && pos <= table.length ? table[pos - 1] : 0);

/** Base points plus the points of the picked finishing positions (null = DNF), highest first. */
export function scenario(base: Entry[], picks: Record<string, (number | null)[]>,
  sprintPicks: Record<string, (number | null)[]> = {}): Entry[] {
  return base.map((e) => ({
    id: e.id,
    pts: e.pts + (picks[e.id] ?? []).reduce<number>((n, p) => n + score(RACE_PTS, p), 0)
      + (sprintPicks[e.id] ?? []).reduce<number>((n, p) => n + score(SPRINT_PTS, p), 0),
  })).sort((a, b) => b.pts - a.pts);
}

/** Finishing positions picked for more than one car in the same session (blank / DNF ignored). */
export function clashes(positions: (number | null)[]): number[] {
  const seen = new Set<number>(), twice = new Set<number>();
  for (const p of positions) if (p) (seen.has(p) ? twice : seen).add(p);
  return [...twice].sort((a, b) => a - b);
}

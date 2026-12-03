// Browser-safe helpers for the 2b-1 Stats pages.

/** [year, id, starts, wins, podiums, poles, fastest laps, championship points, title (0|1)] (leaders.json). */
export type Line = [number, string, number, number, number, number, number, number, number];
export type Metric = "wins" | "poles" | "podiums" | "pts" | "starts" | "fl" | "titles" | "pct";
export type Agg = { id: string; starts: number; wins: number; podiums: number; poles: number; fl: number;
  pts: number; titles: number; pct: number };
export type Kind = "count" | "days" | "pct" | "grid";

export const PCT_MIN_STARTS = 10;

/** Career totals over the seasons from..to, ranked by `metric`; win % only with ≥ PCT_MIN_STARTS starts. */
export function aggregate(lines: Line[], from: number, to: number, metric: Metric): Agg[] {
  const m = new Map<string, Agg>();
  for (const [y, id, starts, wins, podiums, poles, fl, pts, title] of lines) {
    if (y < from || y > to) continue;
    const a = m.get(id) ?? { id, starts: 0, wins: 0, podiums: 0, poles: 0, fl: 0, pts: 0, titles: 0, pct: 0 };
    Object.assign(a, { starts: a.starts + starts, wins: a.wins + wins, podiums: a.podiums + podiums,
      poles: a.poles + poles, fl: a.fl + fl, pts: a.pts + pts, titles: a.titles + title });
    m.set(id, a);
  }
  const rows = [...m.values()].map((a) => ({ ...a, pts: Math.round(a.pts * 100) / 100,
    pct: a.starts ? Math.round((1000 * a.wins) / a.starts) / 10 : 0 }));
  return rows.filter((a) => a[metric] > 0 && (metric !== "pct" || a.starts >= PCT_MIN_STARTS))
    .sort((a, b) => b[metric] - a[metric] || b.wins - a.wins || a.id.localeCompare(b.id));
}

// ponytail: an age from a day count can be a day off around leap years; store birth dates if that matters.
export function fmtValue(v: number, kind: Kind): string {
  if (kind === "days") {
    const y = Math.floor(v / 365.2425);
    return `${y}y ${v - Math.round(y * 365.2425)}d`;
  }
  if (kind === "pct") return `${v.toFixed(1)}%`;
  if (kind === "grid") return `P${v}`;
  return v.toLocaleString("en-GB");
}

/** "MM-DD" of a date in the visitor's own timezone (On this day). */
export const dayKey = (d: Date) => `${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

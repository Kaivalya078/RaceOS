import type { Laps, ResultRow } from "./data";

/** Running position per driver, in lap order (index 0 = lap 1 or the first lap they completed). */
export function positionsByLap(laps: Laps): Record<string, number[]> {
  const rows: Record<string, [number, number][]> = {};
  laps.driver.forEach((d, i) => {
    const p = laps.position[i];
    if (p != null) (rows[d] ??= []).push([laps.lap[i], p]);
  });
  return Object.fromEntries(Object.entries(rows).map(([d, r]) => [d, r.sort((a, b) => a[0] - b[0]).map((x) => x[1])]));
}

export type Delta = { code: string; color: string; grid: number; pos: number; delta: number };

/** Places gained (+) or lost (−) from grid to finish, classified drivers only, most gained first. */
export function gainedLost(results: ResultRow[]): Delta[] {
  const starters = results.length;
  return results
    .filter((r) => r.pos != null && /^\d+$/.test(r.classified ?? ""))
    .map((r) => {
      const grid = r.grid && r.grid > 0 ? r.grid : starters;
      return { code: r.code, color: r.color ?? "#8b8f94", grid, pos: r.pos!, delta: grid - r.pos! };
    })
    .sort((a, b) => b.delta - a.delta || a.pos - b.pos);
}

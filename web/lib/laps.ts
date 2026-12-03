import type { Laps } from "./data";

export type BestLap = {
  code: string; best: number | null; s1: number | null; s2: number | null; s3: number | null; theoretical: number | null;
};

const lower = (a: number | null, b: number | null) => (b != null && (a == null || b < a) ? b : a);

/** Each driver's best valid lap and best valid sectors; theoretical = sum of best sectors. Fastest first. */
export function bestLaps(laps: Laps): BestLap[] {
  const by: Record<string, BestLap> = {};
  laps.driver.forEach((d, i) => {
    const b = (by[d] ??= { code: d, best: null, s1: null, s2: null, s3: null, theoretical: null });
    if (!laps.valid[i]) return;
    b.best = lower(b.best, laps.time[i]);
    b.s1 = lower(b.s1, laps.s1[i]);
    b.s2 = lower(b.s2, laps.s2[i]);
    b.s3 = lower(b.s3, laps.s3[i]);
  });
  return Object.values(by)
    .map((b) => ({ ...b, theoretical: b.s1 != null && b.s2 != null && b.s3 != null ? b.s1 + b.s2 + b.s3 : null }))
    .sort((a, b) => (a.best ?? Infinity) - (b.best ?? Infinity));
}

/** Lap-by-lap time difference, b − a (positive = b slower), on laps both drivers completed. */
export function lapDelta(laps: Laps, a: string, b: string): { lap: number; delta: number }[] {
  const times = (code: string) => {
    const m = new Map<number, number>();
    laps.driver.forEach((d, i) => { if (d === code && laps.time[i] != null) m.set(laps.lap[i], laps.time[i]!); });
    return m;
  };
  const ta = times(a), tb = times(b);
  return [...ta.keys()].filter((l) => tb.has(l)).sort((x, y) => x - y)
    .map((lap) => ({ lap, delta: Math.round((tb.get(lap)! - ta.get(lap)!) * 1000) / 1000 }));
}

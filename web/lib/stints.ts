import type { Laps } from "./data";

export type Stint = { code: string; stint: number; compound: string; from: number; to: number };
export type PitStop = { code: string; lap: number; duration_s: number | null };

export const COMPOUND_COLOR: Record<string, string> = {
  SOFT: "#e0483e", MEDIUM: "#f2c94c", HARD: "#e8e4da", INTERMEDIATE: "#43b047", WET: "#2f80ed",
};
export const compoundColor = (c: string) => COMPOUND_COLOR[c] ?? "var(--gravel)";

/** Row indices per driver, in lap order. */
function byDriver(laps: Laps): Map<string, number[]> {
  const m = new Map<string, number[]>();
  laps.driver.forEach((d, i) => { if (!m.has(d)) m.set(d, []); m.get(d)!.push(i); });
  for (const rows of m.values()) rows.sort((a, b) => laps.lap[a] - laps.lap[b]);
  return m;
}

/** Consecutive laps on the same stint number become one bar. */
export function stints(laps: Laps): Stint[] {
  const out: Stint[] = [];
  for (const [code, rows] of byDriver(laps)) {
    let cur: Stint | null = null;
    for (const i of rows) {
      const n: number = laps.stint[i] ?? cur?.stint ?? 1;
      if (cur && cur.stint === n) { cur.to = laps.lap[i]; continue; }
      cur = { code, stint: n, compound: laps.compound[i] ?? "UNKNOWN", from: laps.lap[i], to: laps.lap[i] };
      out.push(cur);
    }
  }
  return out;
}

/** Every pit stop; duration = pit lane time (next lap's pit_out − this lap's pit_in). Not counted: a pit
 *  entry with no lap after it (retirement or end of session) and stops under a red flag (status 5),
 *  where the "pit lane time" is the whole suspension. */
export function pitStops(laps: Laps): PitStop[] {
  const out: PitStop[] = [];
  const red = (i: number) => (laps.track_status[i] ?? "").includes("5");
  for (const [code, rows] of byDriver(laps)) {
    rows.forEach((i, k) => {
      const pin = laps.pit_in[i];
      const next = rows[k + 1];
      if (pin == null || next == null || red(i) || red(next)) return;
      const pout = laps.lap[next] === laps.lap[i] + 1 ? laps.pit_out[next] : null;
      out.push({ code, lap: laps.lap[i], duration_s: pout != null ? Math.round((pout - pin) * 1000) / 1000 : null });
    });
  }
  return out;
}

const median = (v: number[]) => {
  const s = [...v].sort((a, b) => a - b), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

/** Median lap time by tyre age on one compound: valid, green-flag laps, no pit laps, no lap 1. */
export function degradation(laps: Laps, compound: string): { tyreAge: number; median: number; n: number }[] {
  const ages = new Map<number, number[]>();
  laps.driver.forEach((_, i) => {
    const t = laps.time[i], age = laps.tyre_age[i];
    if (laps.compound[i] !== compound || t == null || age == null || laps.valid[i] === false) return;
    if (laps.pit_in[i] != null || laps.pit_out[i] != null || laps.lap[i] === 1) return;
    if (/[4567]/.test(laps.track_status[i] ?? "")) return;
    if (!ages.has(age)) ages.set(age, []);
    ages.get(age)!.push(t);
  });
  return [...ages].sort((a, b) => a[0] - b[0]).map(([tyreAge, v]) => ({ tyreAge, median: median(v), n: v.length }));
}

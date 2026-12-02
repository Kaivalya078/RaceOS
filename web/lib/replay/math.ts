// Replay math, ported from the brainstorm prototype (reference/replay_template.html).
// x/y are FastF1 units (decimetres), y flipped for canvas; d and s are metres along the lap.
import type { Telemetry } from "../data";

export type Lap = Telemetry & { s: number[]; end: number };

/** Gaussian smoothing, radius r, sigma sg. Edges clamp, or with `pin` the series is point-reflected
 *  beyond each end, which keeps both endpoints fixed and straight runs straight. */
export const smooth = (a: number[], r = 4, sg = 2, pin = false) => a.map((_, i) => {
  let s = 0, w = 0;
  const n = a.length, last = n - 1;
  for (let k = -r; k <= r; k++) {
    const j = i + k, g = Math.exp((-k * k) / (2 * sg * sg));
    const v = j >= 0 && j <= last ? a[j]
      : !pin ? a[Math.min(Math.max(j, 0), last)]
      : j < 0 ? 2 * a[0] - a[Math.min(-j, last)] : 2 * a[last] - a[Math.max(2 * last - j, 0)];
    s += v * g; w += g;
  }
  return s / w;
});

const lerp = (a: number, b: number, f: number) => a + (b - a) * f;
const clamp01 = (f: number) => Math.min(Math.max(f, 0), 1);

/** Flip y, smooth the line, and measure its arc length scaled to the lap's final distance.
 *  Ends are pinned: clamped smoothing pulled the start forward and the finish back, leaving the car
 *  stopped ~8 m short of the chequered line. */
export function prepareLap(t: Telemetry): Lap {
  const x = smooth(t.x, 4, 2, true), y = smooth(t.y.map((v) => -v), 4, 2, true);
  return { ...t, x, y, s: arcLength(x, y, t.d[t.d.length - 1]), end: t.t[t.t.length - 1] };
}

/** Cumulative length along a line, scaled so it ends at `total` metres. */
function arcLength(x: number[], y: number[], total: number): number[] {
  const s = [0];
  for (let i = 1; i < x.length; i++) s.push(s[i - 1] + Math.hypot(x[i] - x[i - 1], y[i] - y[i - 1]));
  const k = total / (s[s.length - 1] || 1);
  return s.map((v) => v * k);
}

/** Start and finish the drawn line exactly on the timing line. Position samples are ~15 m apart at speed,
 *  so a lap's first and last samples sit up to a sample either side of the line: drop the ones on the
 *  wrong side (within 30 m of each end) and put the line point itself at both ends. Only the path
 *  changes; distance and time (and so gap and delta) are untouched. `dir` = direction of travel. */
export function pinToLine(lap: Lap, line: [number, number], dir: [number, number], finish = line): Lap {
  const n = lap.x.length, last = lap.s[n - 1];
  const ahead = (i: number, p: [number, number]) => (lap.x[i] - p[0]) * dir[0] + (lap.y[i] - p[1]) * dir[1];
  let a = 0;
  while (a < n - 1 && lap.s[a] < 30 && ahead(a, line) <= 0) a++;
  let b = n - 1;
  while (b > a && last - lap.s[b] < 30 && ahead(b, finish) >= 0) b--;
  const x = [line[0], ...lap.x.slice(a, b + 1), finish[0]], y = [line[1], ...lap.y.slice(a, b + 1), finish[1]];
  return { ...lap, x, y, s: arcLength(x, y, lap.d[lap.d.length - 1]) };
}

/** Last i with arr[i] <= v, clamped so i + 1 is always a valid index. */
export function idx(arr: number[], v: number): number {
  let lo = 0, hi = arr.length - 1;
  if (v <= arr[0]) return 0;
  if (v >= arr[hi]) return hi - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (arr[m] <= v) lo = m; else hi = m; }
  return lo;
}

/** A continuous channel at time t (linear). */
export function sampleAt(lap: Lap, key: "d" | "speed" | "throttle", t: number): number {
  const T = Math.min(Math.max(t, 0), lap.end), i = idx(lap.t, T), arr = lap[key];
  return lerp(arr[i], arr[i + 1], clamp01((T - lap.t[i]) / (lap.t[i + 1] - lap.t[i] || 1)));
}

/** A stepped channel at time t (held value). */
export const stepAt = (lap: Lap, key: "gear" | "brake", t: number): number =>
  lap[key][idx(lap.t, Math.min(Math.max(t, 0), lap.end))];

/** Position = distance driven (smooth, speed-integrated) placed on the driver's own line, Catmull-Rom. */
export function posAt(lap: Lap, t: number): [number, number] {
  const dist = sampleAt(lap, "d", t), n = lap.s.length, i = idx(lap.s, dist);
  const f = clamp01((dist - lap.s[i]) / (lap.s[i + 1] - lap.s[i] || 1));
  const c = (a: number[]) => {
    const p0 = a[Math.max(i - 1, 0)], p1 = a[i], p2 = a[i + 1], p3 = a[Math.min(i + 2, n - 1)];
    return 0.5 * (2 * p1 + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f * f * f);
  };
  return [c(lap.x), c(lap.y)];
}

export function headingAt(lap: Lap, t: number): number {
  const [x0, y0] = posAt(lap, t - 0.3), [x1, y1] = posAt(lap, t + 0.3);
  return Math.atan2(y1 - y0, x1 - x0);
}

/** Time at which the lap reached distance d. */
export function tAtDist(lap: Lap, d: number): number {
  const i = idx(lap.d, d);
  return lerp(lap.t[i], lap.t[i + 1], clamp01((d - lap.d[i]) / (lap.d[i + 1] - lap.d[i] || 1)));
}

/** Who is ahead on the road at time t, and by how long the other takes to reach the same point. */
export function gapAt(a: Lap, b: Lap, t: number): { lead: "a" | "b"; gap: number } {
  const da = sampleAt(a, "d", t), db = sampleAt(b, "d", t);
  const lead = da >= db ? "a" : "b";
  const gap = Math.max(0, t - tAtDist(lead === "a" ? a : b, Math.min(da, db)));
  return { lead, gap };
}

/** Which lap was quicker through each of n equal slices of the shorter lap. */
export function miniSectorWinners(a: Lap, b: Lap, n = 25): ("a" | "b")[] {
  const len = Math.min(a.d[a.d.length - 1], b.d[b.d.length - 1]);
  return Array.from({ length: n }, (_, k) => {
    const d0 = (len * k) / n, d1 = (len * (k + 1)) / n;
    return tAtDist(a, d1) - tAtDist(a, d0) <= tAtDist(b, d1) - tAtDist(b, d0) ? "a" : "b";
  });
}

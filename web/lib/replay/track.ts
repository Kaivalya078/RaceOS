// Track geometry around the reference lap's racing line, ported from the prototype.
import { idx, smooth, type Lap } from "./math";

export type TrackCorner = { n: string; i: number; d: number; side: number };
export type Track = {
  pts: { x: number; y: number; d: number }[];
  normals: { x: number; y: number }[];
  curv: number[];
  /** Centre offset from the racing line along the normal, so the line runs out-in-out. */
  oc: number[];
  /** [fromIndex, toIndex, offsetFromCentre] */
  kerbs: [number, number, number][];
  corners: TrackCorner[];
  halfW: number;
  amp: number;
};

/** halfW is in FastF1 units (decimetres): 55 ≈ a 11 m wide track. */
export function buildTrack(ref: Lap, corners: { n: string; x: number; y: number; d: number }[], halfW = 55): Track {
  const N = ref.x.length;
  const pts = ref.x.map((x, i) => ({ x, y: ref.y[i], d: ref.s[i] })); // s: distance along the drawn line
  const normals = pts.map((_, i) => {
    const a = pts[Math.max(i - 2, 0)], b = pts[Math.min(i + 2, N - 1)];
    const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy) || 1;
    return { x: -dy / L, y: dx / L };
  });
  const curv = pts.map((p, i) => {
    const K = 6, a = pts[Math.max(i - K, 0)], b = pts[Math.min(i + K, N - 1)];
    let dh = Math.atan2(b.y - p.y, b.x - p.x) - Math.atan2(p.y - a.y, p.x - a.x);
    while (dh > Math.PI) dh -= 2 * Math.PI;
    while (dh < -Math.PI) dh += 2 * Math.PI;
    return dh / ((b.d - a.d) * 10 || 1);
  });
  // corners come in data coordinates; the line has y flipped, hence p.y + c.y
  const cs: TrackCorner[] = corners.map((c) => {
    let best = 0, bd = Infinity;
    pts.forEach((p, i) => { const dd = (p.x - c.x) ** 2 + (p.y + c.y) ** 2; if (dd < bd) { bd = dd; best = i; } });
    let sum = 0;
    for (let k = Math.max(best - 8, 0); k <= Math.min(best + 8, N - 1); k++) sum += curv[k];
    return { n: c.n, i: best, d: pts[best].d, side: Math.sign(sum) || 1 }; // side +1: inside is +normal
  });
  const amp = halfW - 12, g = (x: number, sg: number) => Math.exp((-x * x) / (2 * sg * sg));
  const raw = pts.map((p) => {
    let o = 0;
    for (const c of cs) {
      const ds = p.d - c.d;
      o += -c.side * amp * g(ds, 28); // apex: line on the inside edge
      o += c.side * amp * 0.8 * g(ds - 85, 35); // exit: line runs out to the outside edge
    }
    return Math.max(-amp, Math.min(amp, o));
  });
  const oc = smooth(raw, 6, 3);
  const run = (d0: number, d1: number): [number, number] => [idx(ref.s, Math.max(d0, 0)), Math.min(idx(ref.s, d1) + 1, N - 1)];
  const kerbs: [number, number, number][] = cs.flatMap((c) => [
    [...run(c.d - 30, c.d + 30), c.side * (halfW - 6)] as [number, number, number],
    [...run(c.d + 50, c.d + 120), -c.side * (halfW - 6)] as [number, number, number],
  ]);
  return { pts, normals, curv, oc, kerbs, corners: cs, halfW, amp };
}

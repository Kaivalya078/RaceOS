// Canvas drawing for the lap replay, ported from the brainstorm prototype.
// World units are FastF1's (decimetres, y flipped); screen-space helpers take device pixels.
import { idx, posAt, tAtDist, type Lap } from "@/lib/replay/math";
import type { Track } from "@/lib/replay/track";

export type Car = { lap: Lap; code: string; color: string };

/** Dark text on light team colours (e.g. a team-mate drawn in line paint), white otherwise. */
export function ink(hex: string): string {
  const n = parseInt(hex.slice(1), 16), [r, g, b] = [n >> 16, (n >> 8) & 255, n & 255];
  return 0.299 * r + 0.587 * g + 0.114 * b > 160 ? "#121417" : "#fff";
}

/** A line `o` units off the track centre, between two point indices. */
export function offsetPath(tr: Track, o: number, from = 0, to = tr.pts.length - 1, close = true): Path2D {
  const p = new Path2D();
  for (let i = from; i <= to; i++) {
    const n = tr.normals[i], q = tr.pts[i], k = tr.oc[i] + o;
    if (i === from) p.moveTo(q.x + n.x * k, q.y + n.y * k); else p.lineTo(q.x + n.x * k, q.y + n.y * k);
  }
  if (close) p.closePath();
  return p;
}

export type TrackPaths = { centre: Path2D; edges: Path2D[]; kerbs: Path2D[] };

export const trackPaths = (tr: Track): TrackPaths => ({
  centre: offsetPath(tr, 0),
  edges: [offsetPath(tr, tr.halfW), offsetPath(tr, -tr.halfW)],
  kerbs: tr.kerbs.map(([f, t, o]) => offsetPath(tr, o, f, t, false)),
});

export function drawTrack(ctx: CanvasRenderingContext2D, tr: Track, paths: TrackPaths, dpr: number) {
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  ctx.strokeStyle = "#15181b"; ctx.lineWidth = tr.halfW * 2 + 120; ctx.stroke(paths.centre); // run-off
  ctx.strokeStyle = "#24282d"; ctx.lineWidth = tr.halfW * 2; ctx.stroke(paths.centre); // asphalt
  ctx.lineCap = "butt"; ctx.lineWidth = 12;
  for (const k of paths.kerbs) {
    ctx.setLineDash([]); ctx.strokeStyle = "#e8e4da"; ctx.stroke(k);
    ctx.setLineDash([18, 18]); ctx.strokeStyle = "#cf2e2e"; ctx.stroke(k);
  }
  ctx.setLineDash([]); ctx.lineCap = "round";
  ctx.strokeStyle = "rgba(232,228,218,.9)"; ctx.lineWidth = 3;
  ctx.shadowColor = "rgba(232,228,218,.6)"; ctx.shadowBlur = 10 * dpr;
  for (const e of paths.edges) ctx.stroke(e);
  ctx.shadowBlur = 0;
  // start/finish chequer
  const n = tr.normals[0], p0 = tr.pts[0], sq = 8, cols = Math.round((tr.halfW * 2) / sq), tx = -n.y, ty = n.x;
  for (let r = 0; r < 2; r++) for (let k = 0; k < cols; k++) {
    ctx.fillStyle = (k + r) % 2 ? "#fff" : "#111";
    const o = tr.oc[0] - tr.halfW + k * sq, along = r * sq;
    const px = p0.x + n.x * o + tx * along, py = p0.y + n.y * o + ty * along;
    ctx.beginPath();
    ctx.moveTo(px, py); ctx.lineTo(px + n.x * sq, py + n.y * sq);
    ctx.lineTo(px + n.x * sq + tx * sq, py + n.y * sq + ty * sq); ctx.lineTo(px + tx * sq, py + ty * sq); ctx.fill();
  }
}

/** Top-down car, nose along heading h, drawn 1.7× real size for legibility. */
export function drawCar(ctx: CanvasRenderingContext2D, color: string, x: number, y: number, h: number, dpr: number) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(h + Math.PI / 2); ctx.scale(1.7, 1.7);
  ctx.shadowColor = "rgba(0,0,0,.7)"; ctx.shadowBlur = 12 * dpr;
  const dark = "#0d0f12";
  ctx.fillStyle = dark;
  ([[-10, -20], [10, -20], [-10, 16], [10, 16]] as const).forEach(([cx, cy], k) =>
    ctx.fillRect(cx - 3.2, cy - (k > 1 ? 5 : 4), 6.4, k > 1 ? 10 : 8));
  ctx.fillStyle = color;
  ctx.fillRect(-10, -30, 20, 3);
  ctx.fillRect(-9, 23, 18, 4);
  ctx.beginPath();
  ctx.moveTo(0, -30); ctx.lineTo(2.2, -16); ctx.lineTo(4, -6); ctx.lineTo(7.5, 0); ctx.lineTo(7.5, 10);
  ctx.lineTo(4, 20); ctx.lineTo(-4, 20); ctx.lineTo(-7.5, 10); ctx.lineTo(-7.5, 0); ctx.lineTo(-4, -6); ctx.lineTo(-2.2, -16);
  ctx.closePath(); ctx.fill();
  ctx.shadowBlur = 0;
  ctx.fillStyle = dark; ctx.beginPath(); ctx.ellipse(0, -3, 2.3, 4.5, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "rgba(255,255,255,.18)"; ctx.fillRect(-0.8, -28, 1.6, 22);
  ctx.restore();
}

/** Fading 6 s trail, or the whole lap so far when `full`. */
export function drawTrail(ctx: CanvasRenderingContext2D, car: Car, T: number, full: boolean, dpr: number) {
  const end = Math.min(T, car.lap.end), t0 = full ? 0 : Math.max(0, T - 6);
  const steps = Math.max(2, Math.ceil((end - t0) / 0.05));
  ctx.lineCap = "round"; ctx.lineWidth = 4; ctx.strokeStyle = car.color; ctx.shadowColor = car.color; ctx.shadowBlur = 8 * dpr;
  let prev = posAt(car.lap, t0);
  for (let k = 1; k <= steps; k++) {
    const q = posAt(car.lap, t0 + ((end - t0) * k) / steps);
    ctx.globalAlpha = full ? 0.85 : Math.pow(k / steps, 1.4) * 0.95;
    ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(q[0], q[1]); ctx.stroke();
    prev = q;
  }
  ctx.globalAlpha = 1; ctx.shadowBlur = 0;
}

/** Screen-space labels: boxed turn numbers outside each corner, code tags beside the cars. M = world→screen. */
export function drawLabels(ctx: CanvasRenderingContext2D, tr: Track, M: DOMMatrix, cars: [Car, number, number][],
  font: string, dpr: number) {
  const W = ctx.canvas.width, H = ctx.canvas.height;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.font = `italic 800 ${15 * dpr}px ${font}`;
  for (const c of tr.corners) {
    const n = tr.normals[c.i], p = tr.pts[c.i], o = tr.oc[c.i] - c.side * (tr.halfW + 90);
    const q = M.transformPoint(new DOMPoint(p.x + n.x * o, p.y + n.y * o));
    if (q.x < -60 || q.y < -60 || q.x > W + 60 || q.y > H + 60) continue;
    const label = `T${c.n}`, w = ctx.measureText(label).width + 16 * dpr, h = 24 * dpr;
    ctx.fillStyle = "rgba(20,22,25,.92)"; ctx.fillRect(q.x - w / 2, q.y - h / 2, w, h);
    ctx.fillStyle = "#cf2e2e"; ctx.fillRect(q.x - w / 2, q.y - h / 2, 3 * dpr, h);
    ctx.strokeStyle = "#31363c"; ctx.lineWidth = 1; ctx.strokeRect(q.x - w / 2, q.y - h / 2, w, h);
    ctx.fillStyle = "#fff"; ctx.fillText(label, q.x + 1.5 * dpr, q.y + 1);
  }
  ctx.textBaseline = "alphabetic"; ctx.textAlign = "left";
  ctx.font = `italic 800 ${11 * dpr}px ${font}`;
  for (const [car, x, y] of cars) {
    const q = M.transformPoint(new DOMPoint(x, y)), w = ctx.measureText(car.code).width + 10 * dpr;
    ctx.fillStyle = car.color; ctx.fillRect(q.x + 16 * dpr, q.y - 22 * dpr, w, 15 * dpr);
    ctx.fillStyle = ink(car.color); ctx.fillText(car.code, q.x + 21 * dpr, q.y - 11 * dpr);
  }
}

/** Minimap: the line coloured by who was faster in each mini-sector, with both cars as dots. */
export function drawMini(ctx: CanvasRenderingContext2D, tr: Track, rotation: number, winners: string[], lapLen: number,
  cars: [Car, number][], dpr: number) {
  const W = ctx.canvas.width, H = ctx.canvas.height, pad = 14 * dpr, rot = (rotation * Math.PI) / 180;
  const pts = tr.pts.map((p) => ({ x: p.x * Math.cos(rot) + p.y * Math.sin(rot), y: -p.x * Math.sin(rot) + p.y * Math.cos(rot) }));
  const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const s = Math.min((W - pad * 2) / (x1 - x0), (H - pad * 2) / (y1 - y0));
  const ox = (W - (x1 - x0) * s) / 2, oy = (H - (y1 - y0) * s) / 2;
  const tp = (p: { x: number; y: number }) => [ox + (p.x - x0) * s, oy + (p.y - y0) * s];
  const d = tr.pts.map((p) => p.d), N = pts.length, MS = winners.length;
  ctx.clearRect(0, 0, W, H); ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.lineWidth = 3.5 * dpr;
  for (let k = 0; k < MS; k++) {
    const i0 = idx(d, (lapLen * k) / MS), i1 = Math.min(idx(d, (lapLen * (k + 1)) / MS) + 1, N - 1);
    ctx.strokeStyle = winners[k]; ctx.beginPath();
    for (let i = i0; i <= i1; i++) { const [x, y] = tp(pts[i]); if (i === i0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
    ctx.stroke();
  }
  for (const [car, dist] of cars) {
    const [x, y] = tp(pts[idx(d, dist)]);
    ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(x, y, 4.5 * dpr, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = car.color; ctx.beginPath(); ctx.arc(x, y, 3 * dpr, 0, Math.PI * 2); ctx.fill();
  }
}

export const TRACE_PAD = { l: 48, r: 10 };

/** Speed traces for both laps and the time delta (+ = A ahead), with corner ticks. Returns distance→x. */
export function drawTraces(ctx: CanvasRenderingContext2D, a: Car, b: Car, tr: Track, lapLen: number, font: string, dpr: number) {
  const W = ctx.canvas.width, H = ctx.canvas.height, L = TRACE_PAD.l * dpr, R = W - TRACE_PAD.r * dpr;
  const sH = H * 0.62, dTop = sH + 8 * dpr, dH = H - dTop - 4 * dpr;
  const X = (d: number) => L + (d / lapLen) * (R - L);
  ctx.clearRect(0, 0, W, H);
  ctx.font = `${11 * dpr}px ${font}`; ctx.fillStyle = "#8b8f94"; ctx.textAlign = "left";
  ctx.fillText("Speed", 0, 12 * dpr); ctx.fillText("Delta", 0, dTop + 12 * dpr);
  ctx.strokeStyle = "#2a2f35"; ctx.lineWidth = 1;
  for (const c of tr.corners) {
    ctx.beginPath(); ctx.moveTo(X(c.d), 0); ctx.lineTo(X(c.d), H); ctx.stroke();
    ctx.fillText(c.n, X(c.d) + 2 * dpr, sH - 2 * dpr);
  }
  const Ys = (v: number) => sH - (v / 350) * (sH - 14 * dpr);
  for (const car of [b, a]) {
    ctx.strokeStyle = car.color; ctx.lineWidth = 1.5 * dpr; ctx.beginPath();
    car.lap.d.forEach((d, i) => { if (d > lapLen) return; if (i) ctx.lineTo(X(d), Ys(car.lap.speed[i])); else ctx.moveTo(X(d), Ys(car.lap.speed[i])); });
    ctx.stroke();
  }
  const pts: [number, number][] = [];
  let mx = 0.05;
  for (let k = 0; k <= 400; k++) {
    const d = (lapLen * k) / 400, v = tAtDist(b.lap, d) - tAtDist(a.lap, d);
    pts.push([d, v]); mx = Math.max(mx, Math.abs(v));
  }
  const mid = dTop + dH / 2, Yd = (v: number) => mid - (v / mx) * (dH / 2 - 2 * dpr);
  ctx.strokeStyle = "#31363c"; ctx.beginPath(); ctx.moveTo(L, mid); ctx.lineTo(R, mid); ctx.stroke();
  ctx.lineWidth = 1.5 * dpr;
  for (let k = 1; k < pts.length; k++) {
    ctx.strokeStyle = pts[k][1] >= 0 ? a.color : b.color;
    ctx.beginPath(); ctx.moveTo(X(pts[k - 1][0]), Yd(pts[k - 1][1])); ctx.lineTo(X(pts[k][0]), Yd(pts[k][1])); ctx.stroke();
  }
  ctx.fillStyle = "#8b8f94"; ctx.fillText(`±${mx.toFixed(2)} s`, 0, dTop + 28 * dpr);
  return X;
}

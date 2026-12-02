// Synthetic laps for the replay tests. x/y in decimetres (FastF1 units), d in metres.
import type { Telemetry } from "../data";

/** Deterministic noise in [-1, 1]. */
const noise = (i: number) => Math.sin(i * 12.9898) * 43758.5453 % 1;

/** A circle of `len` m at constant `speed` m/s, uneven timestamps, GPS noise ±`jitter` dm across and ±`along` m along the track. */
export function circleLap(len = 2000, speed = 50, jitter = 10, dt = 0.25, along = 6): Telemetry {
  const r = (len * 10) / (2 * Math.PI);
  const t: number[] = [0];
  while (t[t.length - 1] < len / speed) t.push(Math.min(len / speed, t[t.length - 1] + dt * (1 + 0.95 * noise(t.length))));
  const d = t.map((v) => v * speed);
  const a = d.map((v, i) => ((v + along * noise(i + 3000)) / len) * 2 * Math.PI);
  return {
    lap: 1, lap_time: t[t.length - 1], t, d,
    x: a.map((v, i) => r * Math.cos(v) + jitter * noise(i + 1000)),
    y: a.map((v, i) => r * Math.sin(v) + jitter * noise(i + 2000)),
    speed: t.map(() => speed * 3.6), throttle: t.map(() => 100), gear: t.map(() => 7), brake: t.map(() => 0),
  };
}

/** 600 m straight along +x, a 90° right-hander (radius 50 m), then 600 m straight; 40 m/s, 0.2 s samples. */
export function rightHanderLap(): Telemetry {
  const R = 50, arc = (Math.PI / 2) * R, len = 600 + arc + 600, speed = 40;
  const t: number[] = [], d: number[] = [], x: number[] = [], y: number[] = [];
  for (let s = 0; s <= len; s += speed * 0.2) {
    let px: number, py: number;
    if (s <= 600) { px = s; py = 0; }
    else if (s <= 600 + arc) { const th = (s - 600) / R; px = 600 + R * Math.sin(th); py = -R + R * Math.cos(th); }
    else { px = 600 + R; py = -R - (s - 600 - arc); }
    t.push(s / speed); d.push(s); x.push(px * 10); y.push(py * 10);
  }
  return {
    lap: 1, lap_time: t[t.length - 1], t, d, x, y,
    speed: t.map(() => speed * 3.6), throttle: t.map(() => 100), gear: t.map(() => 6), brake: t.map(() => 0),
  };
}

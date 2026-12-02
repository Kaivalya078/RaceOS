import { describe, expect, it } from "vitest";
import { circleLap } from "./fixtures";
import { gapAt, pinToLine, posAt, prepareLap, sampleAt, tAtDist } from "./math";

describe("posAt", () => {
  // Mean change in implied speed between consecutive 1/60 s frames, km/h.
  const jerk = (pos: (t: number) => number[], end: number) => {
    const f = 1 / 60, kmh: number[] = [];
    for (let T = 1; T < end - 1; T += f) {
      const [x0, y0] = pos(T), [x1, y1] = pos(T + f);
      kmh.push((Math.hypot(x1 - x0, y1 - y0) / 10 / f) * 3.6);
    }
    return kmh.slice(1).reduce((s, v, i) => s + Math.abs(v - kmh[i]), 0) / (kmh.length - 1);
  };

  it("moves smoothly between 60 fps frames despite uneven timestamps and GPS noise", () => {
    const raw = circleLap();
    const lap = prepareLap(raw);
    // control: raw x/y interpolated by time is visibly jerky on this fixture (real Abu Dhabi lap: 5.7)
    const rawPos = (T: number) => {
      const i = raw.t.findIndex((t) => t > T) - 1, f = (T - raw.t[i]) / (raw.t[i + 1] - raw.t[i]);
      return [raw.x[i] + (raw.x[i + 1] - raw.x[i]) * f, raw.y[i] + (raw.y[i + 1] - raw.y[i]) * f];
    };
    expect(jerk(rawPos, lap.end)).toBeGreaterThan(5);
    expect(jerk((T) => posAt(lap, T), lap.end)).toBeLessThan(5);
  });
});

describe("gapAt", () => {
  it("reports a uniform 0.2 s deficit", () => {
    const raw = circleLap();
    const a = prepareLap(raw);
    const b = prepareLap({ ...raw, t: raw.t.map((v, i) => (i ? v + 0.2 : 0)), lap_time: raw.lap_time + 0.2 });
    const g = gapAt(a, b, a.end / 2);
    expect(g.lead).toBe("a");
    expect(g.gap).toBeGreaterThan(0.18);
    expect(g.gap).toBeLessThan(0.22);
  });
});

describe("tAtDist", () => {
  it("inverts sampleAt(lap, 'd', t) within 1 ms", () => {
    const lap = prepareLap(circleLap());
    for (const T of [0.5, 7.3, 21.9, 39.2]) expect(Math.abs(tAtDist(lap, sampleAt(lap, "d", T)) - T)).toBeLessThan(0.001);
  });
});

describe("prepareLap", () => {
  it("keeps the lap's ends in place, so the car finishes on the line it started from", () => {
    const lap = prepareLap(circleLap(2000, 50, 0, 0.25, 0)); // noise-free circle, ~12 m between samples
    const [x, y] = posAt(lap, lap.end);
    expect(Math.hypot(x - lap.x[0], y - lap.y[0]) / 10).toBeLessThan(1); // metres
  });
});

describe("pinToLine", () => {
  // a 1 km straight along +x at 50 m/s; positions sampled with an along-track offset (dm)
  const straight = (shift: number) => {
    const t = Array.from({ length: 81 }, (_, i) => i * 0.25), d = t.map((v) => v * 50);
    return prepareLap({ lap: 1, lap_time: 20, t, d, x: d.map((v) => v * 10 + shift), y: d.map(() => 0),
      speed: t.map(() => 180), throttle: t.map(() => 100), gear: t.map(() => 7), brake: t.map(() => 0) });
  };
  const line: [number, number] = [0, 0], dir: [number, number] = [1, 0], finish: [number, number] = [10000, 0];

  it.each([["ends short of the line", -100], ["overshoots the line", 100]])("finishes on the line when the data %s", (_, shift) => {
    const lap = pinToLine(straight(shift as number), line, dir, finish);
    const [x, y] = posAt(lap, lap.end);
    expect(Math.hypot(x - finish[0], y - finish[1])).toBeLessThan(1);
    const [x0] = posAt(lap, 0);
    expect(Math.abs(x0 - line[0])).toBeLessThan(50); // starts within 5 m of the line (d[0] = 0)
    // never drives backwards
    let prev = -Infinity;
    for (let T = 0; T <= lap.end; T += 1 / 60) { const [px] = posAt(lap, T); expect(px).toBeGreaterThanOrEqual(prev - 1e-6); prev = px; }
  });
});

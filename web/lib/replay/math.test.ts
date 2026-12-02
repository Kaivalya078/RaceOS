import { describe, expect, it } from "vitest";
import { circleLap } from "./fixtures";
import { gapAt, posAt, prepareLap, sampleAt, tAtDist } from "./math";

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

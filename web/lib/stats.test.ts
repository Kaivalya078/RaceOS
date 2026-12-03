import { describe, expect, it } from "vitest";
import { aggregate, dayKey, fmtValue, type Line } from "./stats";

const L: Line[] = [
  [2020, "ham", 17, 11, 14, 10, 6, 347, 1], [2021, "ham", 22, 8, 17, 5, 6, 387.5, 0],
  [2021, "ver", 22, 10, 18, 10, 6, 395.5, 1], [1999, "old", 5, 3, 4, 1, 0, 30, 0],
];

describe("aggregate", () => {
  it("adds up only the seasons in range and ranks by the metric", () => {
    const r = aggregate(L, 2020, 2021, "wins");
    expect(r.map((x) => [x.id, x.wins])).toEqual([["ham", 19], ["ver", 10]]);
    expect(r[0]).toMatchObject({ starts: 39, titles: 1, pts: 734.5 });
  });
  it("ranks win % only for drivers with at least 10 starts in range", () => {
    expect(aggregate(L, 1990, 2021, "pct").map((x) => x.id)).toEqual(["ham", "ver"]);
    expect(aggregate(L, 1999, 1999, "pct")).toEqual([]);
  });
  it("drops entries with nothing in the chosen metric", () => {
    expect(aggregate(L, 1999, 1999, "titles")).toEqual([]);
  });
});

describe("fmtValue", () => {
  it("formats ages, percentages and grid slots", () => {
    expect(fmtValue(6802, "days")).toBe("18y 228d");
    expect(fmtValue(47.1, "pct")).toBe("47.1%");
    expect(fmtValue(22, "grid")).toBe("P22");
    expect(fmtValue(5293.5, "count")).toBe("5,293.5");
  });
});

describe("dayKey", () => {
  it("uses the visitor's own calendar day, not UTC's", () => {
    expect(dayKey(new Date(2026, 11, 4, 0, 30))).toBe("12-04"); // 00:30 local is still 3 Dec in UTC east of London
  });
});

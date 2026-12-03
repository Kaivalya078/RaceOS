import { describe, expect, it } from "vitest";
import { liveBattles, maxLeft, ranges, scenario } from "./hopium";

const CON = [
  { id: "mercedes", pts: 709 }, { id: "ferrari", pts: 531 }, { id: "red-bull", pts: 456 },
  { id: "mclaren", pts: 456 }, { id: "racing-bulls", pts: 116 },
];

describe("maxLeft", () => {
  it("counts the points still available", () => {
    expect(maxLeft([{ run: true, sprint: false }, { run: false, sprint: false }], 1)).toBe(25);
    expect(maxLeft([{ run: false, sprint: true }], 1)).toBe(33);
    expect(maxLeft([{ run: false, sprint: false }], 2)).toBe(43);
  });
});

describe("ranges", () => {
  const r = Object.fromEntries(ranges(CON, 43).map((x) => [x.id, x]));
  it("locks what can no longer change", () => {
    expect(r.mercedes).toMatchObject({ best: 1, worst: 1 });
    expect(r.ferrari).toMatchObject({ best: 2, worst: 2 });
  });
  it("leaves level teams fighting, flagged for countback", () => {
    expect(r["red-bull"]).toMatchObject({ best: 3, worst: 4, countback: true });
    expect(r.mclaren).toMatchObject({ best: 3, worst: 4, countback: true });
    expect(r["racing-bulls"].best).toBe(5);
  });
  it("knows a decided drivers' title", () => {
    const d = Object.fromEntries(ranges([{ id: "kimi-antonelli", pts: 427 }, { id: "max-verstappen", pts: 316 }], 25)
      .map((x) => [x.id, x]));
    expect(d["kimi-antonelli"]).toMatchObject({ best: 1, worst: 1 });
    expect(d["max-verstappen"].best).toBe(2);
  });
});

describe("liveBattles", () => {
  it("groups entries whose possible positions overlap", () => {
    expect(liveBattles(ranges(CON, 43))).toEqual([["red-bull", "mclaren"]]);
  });
});

describe("scenario", () => {
  const base = [{ id: "red-bull", pts: 456 }, { id: "mclaren", pts: 456 }];
  it("adds the points of the picked finishes", () => {
    expect(scenario(base, { "red-bull": [1, 8], mclaren: [2, 4] })).toEqual([
      { id: "mclaren", pts: 486 }, { id: "red-bull", pts: 485 },
    ]);
  });
  it("scores nothing for a DNF or outside the top ten", () => {
    expect(scenario(base, { "red-bull": [null, 11], mclaren: [10] })).toEqual([
      { id: "mclaren", pts: 457 }, { id: "red-bull", pts: 456 },
    ]);
  });
  it("leaves a tie level", () => {
    const out = scenario(base, { "red-bull": [1], mclaren: [1] });
    expect(out[0].pts).toBe(out[1].pts);
  });
});

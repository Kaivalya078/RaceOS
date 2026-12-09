import { describe, expect, it } from "vitest";
import { compare, planName, SAME, stopsText } from "./whatif";

describe("what-if helpers", () => {
  it("names a plan", () => {
    expect(planName(["MEDIUM", "HARD"])).toBe("Medium → Hard");
    expect(planName(["SOFT", "MEDIUM", "SOFT"])).toBe("Soft → Medium → Soft");
  });
  it("writes the stop laps", () => {
    expect(stopsText([22])).toBe("stop on lap 22");
    expect(stopsText([18, 37])).toBe("stops on laps 18, 37");
  });
  it("calls small gaps about the same", () => {
    expect(compare(5.3, 5.0)).toEqual({ text: "about the same", tone: "flat" });
    expect(compare(4.7, 5.0)).toEqual({ text: "about the same", tone: "flat" });
  });
  it("counts exactly SAME places as a difference", () => {
    expect(SAME).toBe(0.5);
    expect(compare(5.5, 5.0).tone).toBe("down");
    expect(compare(4.5, 5.0).tone).toBe("up");
  });
  it("says better or worse, with a singular place", () => {
    expect(compare(3.8, 5.0)).toEqual({ text: "1.2 places better", tone: "up" });
    expect(compare(6.2, 5.0)).toEqual({ text: "1.2 places worse", tone: "down" });
    expect(compare(6.0, 5.0)).toEqual({ text: "1.0 place worse", tone: "down" });
  });
});

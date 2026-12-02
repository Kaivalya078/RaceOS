import { describe, expect, it } from "vitest";
import { fmtGap, fmtLap, ordinal } from "./format";

describe("format", () => {
  it("formats lap times", () => {
    expect(fmtLap(82.207)).toBe("1:22.207");
    expect(fmtLap(59.9)).toBe("59.900");
    expect(fmtLap(5167.469)).toBe("1:26:07.469");
  });
  it("formats gaps", () => {
    expect(fmtGap(12.594)).toBe("+12.594");
  });
  it("makes ordinals", () => {
    expect(ordinal(13)).toBe("13th");
    expect(ordinal(22)).toBe("22nd");
    expect(ordinal(1)).toBe("1st");
  });
});

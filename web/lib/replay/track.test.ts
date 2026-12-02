import { describe, expect, it } from "vitest";
import { rightHanderLap } from "./fixtures";
import { idx, prepareLap } from "./math";
import { buildTrack } from "./track";

describe("buildTrack", () => {
  it("puts the apex kerb on the inside, the exit kerb outside, and the line on the inside at the apex", () => {
    const lap = prepareLap(rightHanderLap());
    const apexD = 600 + (Math.PI / 4) * 50;
    const i = idx(lap.d, apexD);
    // corners are in data coordinates (y not flipped)
    const track = buildTrack(lap, [{ n: "1", x: lap.x[i], y: -lap.y[i], d: apexD }]);
    const c = track.corners[0];
    expect(c.side).toBe(1); // right-hander: inside is +normal on the flipped canvas
    const [apex, exit] = track.kerbs;
    expect(Math.sign(apex[2])).toBe(c.side);
    expect(Math.sign(exit[2])).toBe(-c.side);
    expect(Math.sign(track.oc[c.i])).toBe(-c.side);
    expect(Math.abs(track.oc[c.i])).toBeLessThanOrEqual(track.amp);
  });
});

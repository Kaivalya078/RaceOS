// Browser-safe helpers for lap replays (used by the replay pages and the Compare laps section).
import type { Summary } from "@/lib/data";

export type Pickable = { code: string; name: string; color: string };

/** Drivers with a recorded fastest lap in the session, in finishing order: who can be replayed. */
export function replayDrivers(s: Pick<Summary, "drivers" | "results">): Pickable[] {
  const ref = new Map(s.drivers.map((d) => [d.code, d]));
  return [...s.results].sort((a, b) => (a.pos ?? 99) - (b.pos ?? 99))
    .filter((d) => ref.get(d.code)?.fastest)
    .map((d) => ({ code: d.code, name: d.name ?? ref.get(d.code)?.name ?? d.code, color: d.color ?? ref.get(d.code)?.color ?? "#8b8f94" }));
}

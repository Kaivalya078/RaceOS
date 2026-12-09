// Pure helpers for the What-if tab (no fs: safe in client components).

/** A place difference smaller than this is within the simulator's own error (it replays a race to ~1 place). */
export const SAME = 0.5;

const cap = (s: string) => s.charAt(0) + s.slice(1).toLowerCase();

export const planName = (compounds: string[]): string => compounds.map(cap).join(" → ");

export const stopsText = (stops: number[]): string =>
  stops.length === 1 ? `stop on lap ${stops[0]}` : `stops on laps ${stops.join(", ")}`;

/** How a plan's expected finishing place compares with what the driver really ran. Lower place is better. */
export function compare(place: number, realPlace: number): { text: string; tone: "up" | "down" | "flat" } {
  const diff = place - realPlace;
  if (Math.abs(diff) < SAME) return { text: "about the same", tone: "flat" };
  const n = Math.abs(diff).toFixed(1);
  return { text: `${n} ${n === "1.0" ? "place" : "places"} ${diff < 0 ? "better" : "worse"}`, tone: diff < 0 ? "up" : "down" };
}

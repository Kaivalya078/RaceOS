export function fmtLap(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = (seconds % 60).toFixed(3).padStart(6, "0");
  if (h) return `${h}:${String(m).padStart(2, "0")}:${s}`;
  return m ? `${m}:${s}` : (seconds % 60).toFixed(3);
}

export const fmtGap = (seconds: number): string => `+${seconds.toFixed(3)}`;

export function ordinal(n: number): string {
  const t = n % 100;
  const suf = t >= 10 && t <= 20 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] ?? "th";
  return `${n}${suf}`;
}

export const fmtDate = (iso: string | null): string =>
  iso ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }) : "";

/** "Abu Dhabi Grand Prix" → ["Abu Dhabi", "Grand Prix"] so the title can break where a person would. */
export const splitEventName = (name: string): [string, string] =>
  name.endsWith(" Grand Prix") ? [name.slice(0, -" Grand Prix".length), "Grand Prix"] : [name, ""];

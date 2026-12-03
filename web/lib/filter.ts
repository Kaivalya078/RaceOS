// Pure helpers the browser runs (no node:fs here, unlike history.ts).
import type { HDriverRow } from "./history";

export type DriverQuery = { q: string; decade: number | null; nat: string | null };

const fold = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/** Name search ignores accents and case; decade matches any career that overlaps it. */
export function matchDriver(r: HDriverRow, { q, decade, nat }: DriverQuery): boolean {
  if (q && !fold(r.name).includes(fold(q.trim()))) return false;
  if (nat && r.nat !== nat) return false;
  if (decade != null && (r.from == null || r.to == null || r.to < decade || r.from > decade + 9)) return false;
  return true;
}

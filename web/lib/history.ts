// Build-time only: reads the history JSON written by export.py into web/data/history (not deployed).
import type { Kind } from "@/lib/stats";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

export type HCalendarRow = {
  round: number; slug: string; name: string; date: string; circuit: { id: string; name: string };
  winner: string | null; run: boolean; cc: string | null; lat: number; lng: number; sprint: boolean;
  sessions: { kind: string; start: string }[];
};
export type HStanding = {
  pos: number | null; pos_text: string; driver: string; pts: number; champion: boolean; team: string | null; by_round: (number | null)[];
  finishes: (string | null)[];
};
export type HConStanding = {
  pos: number | null; pos_text: string; constructor: string; engine: string | null; pts: number; champion: boolean;
};
export type HSeason = { year: number; calendar: HCalendarRow[]; drivers: HStanding[]; constructors: HConStanding[] };
export type HSeasonRow = { year: number; races: number; champion: string | null };

type Base = { pos: number | null; pos_text: string; driver: string; constructor: string | null; engine: string | null };
export type HResult = Base & {
  laps: number | null; time: string | null; gap: string | null; reason: string | null; pts: number | null;
  grid: number | null; fl: boolean;
};
export type HQuali = Base & { time: string | null; q1: string | null; q2: string | null; q3: string | null; gap: string | null };
export type HGrid = Base & { penalty: string | null };
export type HPit = { driver: string; constructor: string | null; stop: number | null; lap: number | null; time: string | null };
export type HPractice = Base & { time: string | null; gap: string | null; laps: number | null };
export type HRace = {
  name: string; year: number; round: number; date: string; slug: string; circuit: { id: string; name: string };
  run: boolean; sessions: string[]; p1_codes?: Record<string, string>;
  results: HResult[]; sprint: HResult[]; qualifying: HQuali[]; grid: HGrid[]; pit_stops: HPit[];
  practice: Record<string, HPractice[]>;
};

export type Totals = {
  entries: number; starts: number; wins: number; podiums: number; poles: number; fastest_laps: number; points: number;
};
export type HDriverRow = {
  id: string; name: string; nat: string; cc: string | null; from: number | null; to: number | null; starts: number; wins: number; titles: number;
};
export type HDriver = {
  id: string; name: string; full_name: string; nationality: string; cc: string | null; born: string; died: string | null; titles: number;
  totals: Totals; seasons: { year: number; teams: string[]; pos: string | null; pts: number | null }[];
  results: { year: number; round: number; slug: string; pos: number | null; pos_text: string; constructor: string }[];
};
export type HConstructor = {
  id: string; name: string; full_name: string; nationality: string; cc: string | null; titles: number; totals: Totals;
  seasons: { year: number; engines: string[]; drivers: string[]; pos: string | null; pts: number | null }[];
  /** The team's whole name-change chain, oldest first, own entry included; empty if it never changed name. */
  lineage: { id: string; from: number; to: number | null }[];
};
export type HCircuitRow = { id: string; name: string; place: string; country: string; cc: string | null; races: number; last: number | null };
export type HCircuit = {
  id: string; name: string; place: string; country: string; cc: string | null; length: number; turns: number; type: string; direction: string;
  races: { year: number; round: number; slug: string; winner: string | null; run: boolean }[];
  outline: { year: number; slug: string; session: string } | null;
};

const ROOT = path.join(process.cwd(), "data", "history");
const cache = new Map<string, unknown>();
function read<T>(...parts: string[]): T {
  const p = path.join(ROOT, ...parts);
  if (!cache.has(p)) cache.set(p, JSON.parse(readFileSync(p, "utf-8")));
  return cache.get(p) as T;
}

export const getSeasons = () => read<HSeasonRow[]>("seasons.json");
export const getSeason = (year: number) => read<HSeason>("seasons", `${year}.json`);
export const getRace = (year: number, slug: string) => read<HRace>("races", String(year), `${slug}.json`);
export const getDrivers = () => read<HDriverRow[]>("drivers.json");
export const getDriver = (id: string) => read<HDriver>("drivers", `${id}.json`);
export const getConstructors = () => read<HDriverRow[]>("constructors.json");
export const getConstructor = (id: string) => read<HConstructor>("constructors", `${id}.json`);
export const getCircuits = () => read<HCircuitRow[]>("circuits.json");
export const getCircuit = (id: string) => read<HCircuit>("circuits", `${id}.json`);

// 2b-1 Stats (build-only files written by app/history/stats.py)
export type RaceRef = { year: number; slug: string; name: string };
export type HRecord = { key: string; title: string; group: "drivers" | "teams"; kind: Kind;
  rows: { id: string; value: number; year?: number; race?: RaceRef }[] };
type Since = { n: number; race: RaceRef | null };
export type HTrend = { id: string; team?: string; streaks: { points: number; podiums: number; finishes: number };
  since: { win: Since; podium: Since; pole: Since }; form: { last5: number; season: number } };
export type HTrends = { after: RaceRef; drivers: HTrend[]; teams: HTrend[] };
export type HNationRow = { id: string; name: string; cc: string | null; drivers: number; teams: number; wins: number;
  titles: number };
type NationEntry = { id: string; from: number | null; to: number | null; wins: number; titles: number };
export type HNation = { id: string; name: string; cc: string | null; drivers: NationEntry[]; teams: NationEntry[];
  home: (RaceRef & { winner: string })[] };

export const getRecords = () => read<HRecord[]>("records.json");
export const getTrends = () => read<HTrends>("trends.json");
export const getNations = () => read<HNationRow[]>("nations.json");
export const getNation = (id: string) => read<HNation>("nations", `${id}.json`);
export const nationParams = () => getNations().map((n) => ({ id: n.id }));

// 2b-2 Engines (build-only, app/history/compare.py)
export type HEngineRow = { id: string; name: string; cc: string | null; from: number | null; to: number | null;
  teams: number; wins: number; poles: number; c_titles: number; d_titles: number };
export type HEngine = { id: string; name: string; cc: string | null; years: { year: number; teams: string[]; wins: number;
  poles: number; c_title: string | null; d_title: string | null }[] };
export const getEngines = () => read<HEngineRow[]>("engine-index.json");
export const getEngine = (id: string) => read<HEngine>("engines", `${id}.json`);
export const engineParams = () => getEngines().map((e) => ({ id: e.id }));

// Predictor (app/predictor/train.py -> results.json -> run.py)
export type Metrics = { winner: number; podium: number; mae: number; rho: number };
export type CallId = "fri" | "sat";
export type HCall = { pos: number; p_win: number; p_podium: number; p_points: number; why: string[] };
export type HRow = { driver: string; team: string; grid: number | null; qpos: number | null; actual: number | null;
  dnf: boolean; fri: HCall | null; sat: HCall | null };
export type HPrediction = { race: RaceRef; calls: CallId[]; rows: HRow[];
  metrics?: { fri: Metrics; sat: Metrics; grid: Metrics } };
type Top = { driver: string; p: number } | null;
export type HPredictor = { years: number[];
  summary: { fri: { model: Metrics; fastest: Metrics; prev: Metrics }; sat: { model: Metrics; grid: Metrics; quali: Metrics } };
  prob: Record<CallId, { logloss: number; brier: number }>; calibration: Record<CallId, number[][]>;
  sure: Record<CallId, { n: number; hit: number }>;
  races: (RaceRef & { date: string; fri: Top; sat: Top; winner: string })[];
  next: (RaceRef & { calls: CallId[] }) | null };
export const getPredictor = () => read<HPredictor>("predictor.json");
export function getPrediction(year: number, slug: string): HPrediction | null {
  return existsSync(path.join(ROOT, "predictions", String(year), `${slug}.json`))
    ? read<HPrediction>("predictions", String(year), `${slug}.json`) : null;
}

// Strategy lab (app/strategy/whatif.py -> whatif.json -> run.py); optional, null when not exported
export type HWhatIfPlan = { compounds: string[]; stops: number[]; place: number; points: number; real: boolean };
export type HWhatIfDriver = { driver: string; abbr: string; grid: number; actual: number | null;
  retired_lap: number | null; sim_place: number | null; plans: HWhatIfPlan[] };
export type HReplay = { sim: number | null; grid: number | null; alone: number | null; n: number };
export type HWhatIf = { race: RaceRef; laps: number; sc_laps: number[]; vsc_laps: number[]; replay: HReplay;
  drivers: HWhatIfDriver[] };
export type HVerdict = { n: number; eta: number | null; sim: { top1: number; top3: number; logp: number };
  phase_a: number; mh: number; top3_fixed: number; mode: number; hist_logp: number };
export type HStrategyIndex = { races: (RaceRef & { round: number; sim_error: number | null })[];
  replay: { sim: number; grid: number; alone: number; n: number }; verdict: HVerdict | null };
export function getWhatIf(year: number, slug: string): HWhatIf | null {
  return existsSync(path.join(ROOT, "whatif", String(year), `${slug}.json`))
    ? read<HWhatIf>("whatif", String(year), `${slug}.json`) : null;
}
export const getStrategyIndex = (): HStrategyIndex | null =>
  existsSync(path.join(ROOT, "strategy.json")) ? read<HStrategyIndex>("strategy.json") : null;

let names: Map<string, string> | null = null;
/** Display name for a driver, constructor or engine-maker id. Constructor names win over engine names
 *  (same id, e.g. "ferrari"). */
export function nameOf(id: string | null | undefined): string {
  if (!id) return "";
  names ??= new Map([...Object.entries(read<Record<string, string>>("engines.json")),
    ...[...getDrivers(), ...getConstructors()].map((r) => [r.id, r.name] as [string, string])]);
  return names.get(id) ?? id;
}

let ccs: Map<string, string | null> | null = null;
/** Country code (lower-case alpha-2) of a driver or constructor, for its flag. */
export function ccOf(id: string | null | undefined): string | null {
  if (!id) return null;
  ccs ??= new Map([...getConstructors(), ...getDrivers()].map((r) => [r.id, r.cc] as [string, string | null]));
  return ccs.get(id) ?? null;
}

export const seasonParams = () => getSeasons().map((s) => ({ year: String(s.year) }));
export const historyRoundParams = () =>
  getSeasons().flatMap((s) => getSeason(s.year).calendar.map((r) => ({ year: String(s.year), round: r.slug })));

/** Tone of a finishing-position cell: win, podium, a non-finish (DNF, DSQ, …) or plain. */
export function finishTone(t: string | null): "win" | "pod" | "mut" | "" {
  if (t == null) return "";
  const n = Number(t);
  if (!Number.isInteger(n)) return "mut";
  return n === 1 ? "win" : n <= 3 ? "pod" : "";
}

/** Previous and next season around `year` (null at either end). */
export function neighbours(years: number[], year: number): [number | null, number | null] {
  const i = years.indexOf(year);
  return [i > 0 ? years[i - 1] : null, i >= 0 && i < years.length - 1 ? years[i + 1] : null];
}

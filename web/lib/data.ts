// Build-time only: reads the JSON written by export.py into public/data.
import { readFileSync } from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import { historyRoundParams } from "./history";

export type SessionSlug = "fp1" | "fp2" | "fp3" | "sq" | "sprint" | "q" | "race";

export const SESSION_LABEL: Record<SessionSlug, string> = {
  fp1: "Practice 1", fp2: "Practice 2", fp3: "Practice 3", sq: "Sprint qualifying",
  sprint: "Sprint", q: "Qualifying", race: "Race",
};

export type RoundInfo = {
  round: number; slug: string; name: string; location: string; country: string;
  date: string | null; sessions: SessionSlug[];
};
export type Season = { year: number; rounds: RoundInfo[] };
export type Index = { seasons: Season[] };

export type Move = { code: string; grid: number; pos: number };
export type Facts = {
  winner?: string | null; winner_grid?: number | null; pole?: string | null; margin_s?: number | null;
  most_gained?: Move | null; most_lost?: Move | null; fastest?: string | null; gap_s?: number | null;
};
export type ResultRow = {
  code: string; name: string | null; team: string | null; color: string | null; pos: number | null;
  classified: string | null; grid: number | null; status: string | null; time: number | null; pts: number | null;
  q1: number | null; q2: number | null; q3: number | null;
};
export type Corner = { n: string; x: number; y: number; d: number };
export type Circuit = { rotation: number; corners: Corner[]; outline: { x: number[]; y: number[] }; length: number };
export type DriverRef = { code: string; name: string; team: string; color: string; fastest: boolean };
export type Summary = {
  name: string; session: SessionSlug; session_name: string; date: string | null; story: string;
  facts: Facts; results: ResultRow[]; circuit: Circuit; drivers: DriverRef[];
};
export type Laps = {
  driver: string[]; lap: number[]; time: (number | null)[]; s1: (number | null)[]; s2: (number | null)[];
  s3: (number | null)[]; compound: (string | null)[]; tyre_age: (number | null)[]; stint: (number | null)[];
  pit_in: (number | null)[]; pit_out: (number | null)[]; position: (number | null)[];
  track_status: (string | null)[]; valid: (boolean | null)[];
};
export type Telemetry = {
  lap: number; lap_time: number; t: number[]; x: number[]; y: number[]; d: number[];
  speed: number[]; throttle: number[]; gear: number[]; brake: number[];
};

const ROOT = path.join(process.cwd(), "public", "data");

function read<T>(...parts: string[]): T {
  return JSON.parse(readFileSync(path.join(ROOT, ...parts), "utf-8")) as T;
}

export const getIndex = (): Index => read<Index>("index.json");

export function getRound(year: number, slug: string): RoundInfo {
  const r = getIndex().seasons.find((s) => s.year === year)?.rounds.find((r) => r.slug === slug);
  if (!r) throw new Error(`No round ${year}/${slug}`);
  return r;
}

export const getSummary = (year: number, slug: string, s: SessionSlug): Summary =>
  read<Summary>(String(year), slug, s, "summary.json");

export const getLaps = (year: number, slug: string, s: SessionSlug): Laps =>
  read<Laps>(String(year), slug, s, "laps.json");

/** Project 1's (year, round) pairs. */
export const p1RoundParams = () =>
  getIndex().seasons.flatMap((s) => s.rounds.map((r) => ({ year: String(s.year), round: r.slug })));

/** Every (year, round) pair, for generateStaticParams: every race since 1950 plus any Project 1 round. */
export const roundParams = () => {
  const seen = new Set<string>();
  return [...historyRoundParams(), ...p1RoundParams()].filter((p) => !seen.has(`${p.year}/${p.round}`) && !!seen.add(`${p.year}/${p.round}`));
};

/** The Project 1 round, or undefined for history-only rounds. */
export const findRound = (year: number, slug: string): RoundInfo | undefined =>
  getIndex().seasons.find((s) => s.year === year)?.rounds.find((r) => r.slug === slug);

/** The session that sums up a weekend: the race once it has run, else the latest session. */
export const headlineSession = (r: RoundInfo): SessionSlug =>
  r.sessions.includes("race") ? "race" : r.sessions[r.sessions.length - 1];

/** Every (year, round, session) triple, for generateStaticParams. */
export const sessionParams = () =>
  getIndex().seasons.flatMap((s) =>
    s.rounds.flatMap((r) => r.sessions.map((session) => ({ year: String(s.year), round: r.slug, session }))));

export const isRaceLike = (s: SessionSlug) => s === "race" || s === "sprint";
export const isQualiLike = (s: SessionSlug) => s === "q" || s === "sq";
export const familyName = (name: string | null | undefined, code: string) => name?.split(" ").pop() ?? code;

/** Title and description, mirrored into Open Graph. A page's openGraph replaces the layout's whole, so the
 *  shared image (app/opengraph-image.png) is named again here. */
export const pageMeta = (title: string, description: string): Metadata => ({
  title, description,
  openGraph: { title, description, siteName: "RaceOS", type: "website",
    images: [{ url: "/opengraph-image.png", width: 1200, height: 630, type: "image/png" }] },
});

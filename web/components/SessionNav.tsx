import Link from "next/link";
import { getRound, isQualiLike, SESSION_LABEL, type SessionSlug } from "@/lib/data";

export type View = "overview" | "replay" | "laps" | "strategy";
const VIEWS: [View, string, string][] = [
  ["overview", "Overview", ""], ["replay", "Replay", "replay/"], ["laps", "Lap times", "laps/"], ["strategy", "Strategy", "strategy/"],
];

export default function SessionNav({ year, round, session, view }: {
  year: number; round: string; session: SessionSlug; view: View;
}) {
  const base = `/${year}/${round}`;
  // Qualifying has no strategy page: hide the tab there, and send qualifying links to its overview.
  const path = (s: SessionSlug) => (view === "strategy" && isQualiLike(s) ? "" : VIEWS.find((v) => v[0] === view)![2]);
  return (
    <nav className="sessions" aria-label="Session">
      {getRound(year, round).sessions.map((s) => (
        <Link key={s} href={`${base}/${s}/${path(s)}`}
          className={s === session ? "on kerb-tab" : undefined} aria-current={s === session ? "page" : undefined}>
          {SESSION_LABEL[s]}
        </Link>
      ))}
      <span className="views">
        {VIEWS.filter(([v]) => !(v === "strategy" && isQualiLike(session))).map(([v, label, p]) => (
          <Link key={v} href={`${base}/${session}/${p}`} className={v === view ? "on" : undefined}>{label}</Link>
        ))}
      </span>
    </nav>
  );
}

import Link from "next/link";
import { getRound, SESSION_LABEL, type SessionSlug } from "@/lib/data";

export type View = "overview" | "replay" | "laps" | "strategy";
const VIEWS: [View, string, string][] = [
  ["overview", "Overview", ""], ["replay", "Replay", "replay/"], ["laps", "Lap times", "laps/"], ["strategy", "Strategy", "strategy/"],
];

export default function SessionNav({ year, round, session, view }: {
  year: number; round: string; session: SessionSlug; view: View;
}) {
  const base = `/${year}/${round}`;
  return (
    <nav className="sessions" aria-label="Session">
      {getRound(year, round).sessions.map((s) => (
        <Link key={s} href={`${base}/${s}/${VIEWS.find((v) => v[0] === view)![2]}`}
          className={s === session ? "on kerb-tab" : undefined} aria-current={s === session ? "page" : undefined}>
          {SESSION_LABEL[s]}
        </Link>
      ))}
      <span className="views">
        {VIEWS.map(([v, label, path]) => (
          <Link key={v} href={`${base}/${session}/${path}`} className={v === view ? "on" : undefined}>{label}</Link>
        ))}
      </span>
    </nav>
  );
}

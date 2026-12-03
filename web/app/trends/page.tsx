import { Stripe } from "@/components/TeamBadge";
import Who from "@/components/Who";
import { pageMeta } from "@/lib/data";
import { ccOf, getTrends, nameOf, type HTrend, type RaceRef } from "@/lib/history";

export const metadata = pageMeta("Formula 1 trends: streaks, droughts and form – RaceOS",
  "Which streaks are still running, how long since each driver and team last won, and who is in form.");

function Since({ s, what }: { s: { n: number; race: RaceRef | null }; what: string }) {
  if (s.n === 0) return <span className="hot">Last race</span>;
  return <>{s.n}<span className="mut hide-sm"> · {s.race
    ? <a href={`/${s.race.year}/${s.race.slug}/`}>{s.race.year} {s.race.name.replace(" Grand Prix", "")}</a>
    : `never a ${what}`}</span></>;
}

function form(f: HTrend["form"]) {
  const diff = f.last5 - f.season;
  const tag = diff >= 3 ? <span className="tag hot-tag">hot</span> : diff <= -3 ? <span className="tag cold-tag">cold</span> : null;
  return <>{f.last5.toFixed(1)} <span className="mut">/ {f.season.toFixed(1)}</span>{tag}</>;
}

function Table({ rows, teams }: { rows: HTrend[]; teams?: boolean }) {
  return (
    <div className="scroll-x"><table className="rounds">
      <thead><tr><th aria-hidden /><th>{teams ? "Team" : "Driver"}</th>
        <th className="n">In points</th><th className="n">On podium</th><th className="n">Finished</th>
        <th>Since win</th><th>Since podium</th><th>Since pole</th><th>Form (last 5 / season)</th></tr></thead>
      <tbody>{rows.map((t) => (
        <tr key={t.id}>
          <Stripe id={teams ? t.id : t.team} />
          <td><Who id={t.id} name={nameOf(t.id)} cc={ccOf(t.id)} team={teams} /></td>
          <td className="n">{t.streaks.points || ""}</td>
          <td className="n">{t.streaks.podiums || ""}</td>
          <td className="n">{t.streaks.finishes || ""}</td>
          <td><Since s={t.since.win} what="win" /></td>
          <td><Since s={t.since.podium} what="podium" /></td>
          <td><Since s={t.since.pole} what="pole" /></td>
          <td>{form(t.form)}</td>
        </tr>
      ))}</tbody>
    </table></div>
  );
}

export default function TrendsPage() {
  const t = getTrends();
  return (
    <main className="wrap" data-section="trends">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ Trends</b> / after the <a href={`/${t.after.year}/${t.after.slug}/`}>{t.after.year} {t.after.name}</a></div>
        <h1>Trends</h1>
        <p className="lede">Streaks still running (Grands Prix in a row), how many races since each last won, stood on the
          podium or took pole, and average points over the last five races against the season.</p>
      </div></div>
      <section><h2>Drivers</h2><Table rows={t.drivers} /></section>
      <section><h2>Teams</h2><Table rows={t.teams} teams /></section>
    </main>
  );
}

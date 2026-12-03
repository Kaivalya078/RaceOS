import Link from "next/link";
import CircuitOutline from "@/components/CircuitOutline";
import { getIndex, getSummary, headlineSession } from "@/lib/data";
import { fmtDate, splitEventName } from "@/lib/format";

export default function Home() {
  const seasons = [...getIndex().seasons].reverse();
  const latestSeason = seasons[0];
  const latest = latestSeason?.rounds[latestSeason.rounds.length - 1];
  if (!latest) return <main className="wrap"><p className="lede">No sessions exported yet.</p></main>;
  const head = getSummary(latestSeason.year, latest.slug, headlineSession(latest));
  const [title, suffix] = splitEventName(latest.name);

  return (
    <main className="wrap">
      <div className="hero">
        <div>
          <div className="crumb">Latest weekend <b>/ {latest.location}</b> / {fmtDate(latest.date)}</div>
          <h1><Link href={`/${latestSeason.year}/${latest.slug}/`}>{title}{suffix && <><br />{suffix}</>}</Link></h1>
          <p className="lede">{head.story}</p>
        </div>
        <figure className="trackbox">
          <CircuitOutline circuit={head.circuit} />
          <figcaption>{latest.location}, {(head.circuit.length / 1000).toFixed(3)} km</figcaption>
        </figure>
      </div>

      {seasons.map((s) => (
        <section key={s.year} id={`season-${s.year}`}>
          <h2><Link href={`/${s.year}/`}>{s.year} season</Link></h2>
          <table className="rounds">
            <thead>
              <tr><th className="n">Rd</th><th>Grand Prix</th><th className="hide-sm">Date</th><th>Winner</th></tr>
            </thead>
            <tbody>
              {[...s.rounds].reverse().map((r) => {
                const race = r.sessions.includes("race") ? getSummary(s.year, r.slug, "race") : null;
                const winner = race?.results.find((x) => x.code === race.facts.winner);
                return (
                  <tr key={r.slug}>
                    <td className="n">{r.round}</td>
                    <td><Link href={`/${s.year}/${r.slug}/`}>{r.name}</Link></td>
                    <td className="hide-sm mut">{fmtDate(r.date)}</td>
                    <td>{winner?.name ?? <span className="mut">Not run yet</span>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      ))}
    </main>
  );
}

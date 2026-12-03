import Flag from "@/components/Flag";
import { pageMeta } from "@/lib/data";
import { getEngines } from "@/lib/history";

export const metadata = pageMeta("Formula 1 engine makers – RaceOS",
  "Every Formula 1 engine maker since 1950: seasons, teams supplied, wins, poles and championships.");

export default function EnginesPage() {
  const rows = getEngines().filter((e) => e.from != null);
  return (
    <main className="wrap" data-section="engines">
      <div className="hero hero-text"><div>
        <div className="crumb">History <b>/ Engines</b> / {rows.length} makers</div>
        <h1>Engines</h1>
        <p className="lede">Constructors&apos; titles count the engine the champion team used; a drivers&apos; title goes to
          the engine the champion raced with most that season.</p>
      </div></div>
      <section><div className="scroll-x"><table className="rounds">
        <thead><tr><th>Engine</th><th className="n">Years</th><th className="n">Teams</th><th className="n">Wins</th><th className="n">Poles</th>
          <th className="n">Constructors&apos; titles</th><th className="n">Drivers&apos; titles</th></tr></thead>
        <tbody>{rows.map((e) => (
          <tr key={e.id}>
            <td><Flag cc={e.cc} /><a href={`/engines/${e.id}/`}>{e.name}</a></td>
            <td className="n yrs">{e.from === e.to ? e.from : `${e.from}–${e.to}`}</td>
            <td className="n">{e.teams}</td><td className="n">{e.wins || ""}</td><td className="n">{e.poles || ""}</td>
            <td className="n">{e.c_titles || ""}</td><td className="n">{e.d_titles || ""}</td>
          </tr>
        ))}</tbody>
      </table></div></section>
    </main>
  );
}

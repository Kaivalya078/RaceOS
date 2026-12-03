import Flag from "@/components/Flag";
import { pageMeta } from "@/lib/data";
import { getNations } from "@/lib/history";

export const metadata = pageMeta("Formula 1 by nation – RaceOS",
  "Every country that has had a Formula 1 driver: drivers, teams, wins and championships.");

export default function NationsPage() {
  const rows = getNations();
  return (
    <main className="wrap" data-section="nations">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ Nations</b> / {rows.length} countries</div>
        <h1>Nations</h1>
      </div></div>
      <section><div className="scroll-x"><table className="rounds">
        <thead><tr><th>Country</th><th className="n">Drivers</th><th className="n">Teams</th><th className="n">Wins</th><th className="n">Titles</th></tr></thead>
        <tbody>{rows.map((n) => (
          <tr key={n.id}>
            <td><Flag cc={n.cc} /><a href={`/nations/${n.id}/`}>{n.name}</a></td>
            <td className="n">{n.drivers}</td><td className="n">{n.teams || ""}</td>
            <td className="n">{n.wins || ""}</td><td className="n">{n.titles || ""}</td>
          </tr>
        ))}</tbody>
      </table></div></section>
    </main>
  );
}

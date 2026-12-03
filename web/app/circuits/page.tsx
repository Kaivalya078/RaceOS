import Flag from "@/components/Flag";
import { pageMeta } from "@/lib/data";
import { getCircuits } from "@/lib/history";

export const metadata = pageMeta("Every Formula 1 circuit since 1950 – RaceOS",
  "Every circuit that has held a world championship race, with every race and winner.");

export default function CircuitsPage() {
  const rows = [...getCircuits()].sort((a, b) => (b.last ?? 0) - (a.last ?? 0) || a.name.localeCompare(b.name));
  return (
    <main className="wrap" data-section="circuits">
      <div className="hero hero-text"><div>
        <div className="crumb">Circuits <b>/ {rows.length}</b> / newest first</div>
        <h1>Circuits</h1>
      </div></div>
      <section><div className="scroll-x"><table className="rounds">
        <thead><tr><th>Circuit</th><th className="hide-sm">Place</th><th>Country</th><th className="n">Races</th><th className="n">Last</th></tr></thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.id}>
              <td><a href={`/circuits/${c.id}/`}>{c.name}</a></td>
              <td className="hide-sm mut">{c.place}</td>
              <td className="mut"><Flag cc={c.cc} />{c.country}</td>
              <td className="n">{c.races}</td>
              <td className="n yrs">{c.last ?? ""}</td>
            </tr>
          ))}
        </tbody>
      </table></div></section>
    </main>
  );
}

import Who from "@/components/Who";
import { pageMeta } from "@/lib/data";
import { ccOf, getRecords, nameOf, type HRecord } from "@/lib/history";
import { fmtValue } from "@/lib/stats";

export const metadata = pageMeta("Formula 1 record book – RaceOS",
  "All-time Formula 1 records since 1950: most wins, titles and poles, youngest winners, longest streaks.");

function Record({ r }: { r: HRecord }) {
  return (
    <div className="rec">
      <h3>{r.title}</h3>
      <table className="rounds"><tbody>
        {r.rows.map((x, i) => (
          <tr key={`${x.id}-${x.year ?? x.race?.slug ?? i}`}>
            <td className="n mut">{i + 1}</td>
            <td><Who id={x.id} name={nameOf(x.id)} cc={ccOf(x.id)} team={r.group === "teams"} /></td>
            <td className="mut hide-sm">{x.race ? <a href={`/${x.race.year}/${x.race.slug}/`}>{x.race.year}</a> : x.year}</td>
            <td className="n"><b>{fmtValue(x.value, r.kind)}</b></td>
          </tr>
        ))}
      </tbody></table>
    </div>
  );
}

export default function RecordsPage() {
  const all = getRecords();
  return (
    <main className="wrap" data-section="records">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ Records</b> / 1950 to today</div>
        <h1>Record book</h1>
        <p className="lede">The all-time top 10 for each record. Grands Prix only (no sprints); points are championship points.</p>
      </div></div>
      {(["drivers", "teams"] as const).map((g) => (
        <section key={g}>
          <h2>{g === "drivers" ? "Drivers" : "Teams"}</h2>
          <div className="rec-grid">{all.filter((r) => r.group === g).map((r) => <Record key={r.key} r={r} />)}</div>
        </section>
      ))}
    </main>
  );
}

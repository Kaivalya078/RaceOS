import Flag from "@/components/Flag";
import TeamBadge from "@/components/TeamBadge";
import type { Metadata } from "next";
import FinishChart from "@/components/charts/FinishChart";
import { pageMeta } from "@/lib/data";
import { fmtDate } from "@/lib/format";
import { getDriver, getDrivers, getRace, nameOf } from "@/lib/history";

export const dynamicParams = false;
// Every driver, including the ones who only ever ran in practice (race pages link to them too).
export const generateStaticParams = () => getDrivers().map((d) => ({ id: d.id }));

const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? "" : "s"}`;

export async function generateMetadata(props: PageProps<"/drivers/[id]">): Promise<Metadata> {
  const d = getDriver((await props.params).id);
  return pageMeta(`${d.name} – F1 career – RaceOS`,
    `${plural(d.totals.starts, "start")}, ${plural(d.totals.wins, "win")}, ${plural(d.titles, "title")}.`);
}

/** Replay link for the newest 2025+ race that has telemetry and a mapped driver code. */
function replayLink(d: ReturnType<typeof getDriver>): string | null {
  for (const r of [...d.results].reverse()) {
    if (r.year < 2025) break;
    const race = getRace(r.year, r.slug);
    const code = Object.entries(race.p1_codes ?? {}).find(([, id]) => id === d.id)?.[0];
    if (code && race.sessions.includes("race")) return `/${r.year}/${r.slug}/race/replay/?a=${code}`;
  }
  return null;
}

export default async function DriverPage(props: PageProps<"/drivers/[id]">) {
  const d = getDriver((await props.params).id);
  const t = d.totals;
  const replay = replayLink(d);
  const cards: [string, number | string][] = [
    ["Titles", d.titles], ["Starts", t.starts], ["Wins", t.wins], ["Podiums", t.podiums],
    ["Poles", t.poles], ["Fastest laps", t.fastest_laps], ["Points", t.points],
  ];
  return (
    <main className="wrap" data-section="drivers">
      <div className="hero hero-text"><div>
        <div className="crumb"><a href="/drivers/">Drivers</a> <b>/ <Flag cc={d.cc} />{d.nationality}</b> / born {fmtDate(d.born)}{d.died && <>, died {fmtDate(d.died)}</>}</div>
        <h1>{d.name}</h1>
        {d.full_name !== d.name && <p className="lede">{d.full_name}</p>}
        {replay && <p><a className="btn" href={replay}>Compare laps from the latest race</a></p>}
      </div></div>

      {d.totals.entries === 0 && <p className="lede">No championship race entries: took part in practice sessions only.</p>}
      {d.totals.entries > 0 && <dl className="facts wide">
        {cards.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
      </dl>}

      {d.results.length > 1 && (
        <section>
          <h2>Every race</h2>
          <FinishChart results={d.results} />
        </section>
      )}

      {d.seasons.length > 0 && <section>
        <h2>Season by season</h2>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th>Season</th><th>Team</th><th className="n">Pos</th><th className="n">Pts</th></tr></thead>
          <tbody>
            {[...d.seasons].reverse().map((s) => (
              <tr key={s.year}>
                <td><a href={`/${s.year}/`}>{s.year}</a></td>
                <td>{s.teams.map((c, i) => <span key={c}>{i > 0 && " "}<TeamBadge id={c} name={nameOf(c)} /> <a href={`/constructors/${c}/`}>{nameOf(c)}</a></span>)}</td>
                <td className="n">{s.pos ?? "–"}</td>
                <td className="n">{s.pts ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </section>}
    </main>
  );
}

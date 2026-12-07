import Flag from "@/components/Flag";
import { teamStyle } from "@/lib/teams";
import type { Metadata } from "next";
import { pageMeta } from "@/lib/data";
import { ccOf, getConstructor, getConstructors, nameOf } from "@/lib/history";

export const dynamicParams = false;
export const generateStaticParams = () => getConstructors().map((c) => ({ id: c.id }));

const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? "" : "s"}`;

export async function generateMetadata(props: PageProps<"/constructors/[id]">): Promise<Metadata> {
  const c = getConstructor((await props.params).id);
  return pageMeta(`${c.name} – F1 constructor – RaceOS`,
    `${plural(c.totals.starts, "start")}, ${plural(c.totals.wins, "win")}, ${plural(c.titles, "constructors' title")}.`);
}

export default async function ConstructorPage(props: PageProps<"/constructors/[id]">) {
  const c = getConstructor((await props.params).id);
  const t = c.totals;
  const facts: [string, number][] = [
    ["Titles", c.titles], ["Starts", t.starts], ["Wins", t.wins], ["Podiums", t.podiums],
    ["Poles", t.poles], ["Fastest laps", t.fastest_laps], ["Points", t.points],
  ];
  const years = c.seasons.map((s) => s.year);
  const first = c.lineage.findIndex((l) => l.id === c.id), last = c.lineage.findLastIndex((l) => l.id === c.id);
  const before = c.lineage.slice(0, Math.max(first, 0)), after = c.lineage.slice(last + 1);
  const chain = (ls: typeof c.lineage) => ls.map((l, i) => (
    <span key={`${l.id}-${l.from}`}>{i > 0 && ", "}<a href={`/constructors/${l.id}/`}>{nameOf(l.id)}</a> ({l.from}{l.to === l.from ? "" : `–${l.to ?? "now"}`})</span>
  ));
  return (
    <main className="wrap" data-section="constructors">
      <div className="hero hero-text"><div>
        <div className="crumb"><a href="/constructors/">Constructors</a> <b>/ <Flag cc={c.cc} />{c.nationality}</b>{years.length > 0 && <> / {Math.min(...years)}–{Math.max(...years)}</>}</div>
        <h1><span className="h1-stripe" style={{ background: teamStyle(c.id).color }} />{c.name}</h1>
        {c.full_name !== c.name && <p className="lede">{c.full_name}</p>}
        {before.length > 0 && <p className="lede">Previously known as: {chain(before)}</p>}
        {after.length > 0 && <p className="lede">Later became: {chain(after)}</p>}
      </div></div>
      <dl className="facts wide">{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      {c.seasons.length > 0 && (
        <section>
          <h2>Season by season</h2>
          <div className="scroll-x"><table className="rounds">
            <thead><tr><th>Season</th><th>Engine</th><th className="hide-sm">Drivers</th><th className="n">Pos</th><th className="n">Pts</th></tr></thead>
            <tbody>
              {[...c.seasons].reverse().map((s) => (
                <tr key={s.year}>
                  <td><a href={`/${s.year}/`}>{s.year}</a></td>
                  <td>{s.engines.map(nameOf).join(", ")}</td>
                  <td className="hide-sm wrap">{s.drivers.map((d, i) => <span key={d}>{i > 0 && ", "}<Flag cc={ccOf(d)} /><a href={`/drivers/${d}/`}>{nameOf(d)}</a></span>)}</td>
                  <td className="n">{s.pos ?? "–"}</td>
                  <td className="n">{s.pts ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}
    </main>
  );
}

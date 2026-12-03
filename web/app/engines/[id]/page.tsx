import type { Metadata } from "next";
import Flag from "@/components/Flag";
import TeamBadge from "@/components/TeamBadge";
import Who from "@/components/Who";
import { pageMeta } from "@/lib/data";
import { ccOf, engineParams, getEngine, getEngines, nameOf } from "@/lib/history";

export const dynamicParams = false;
export const generateStaticParams = engineParams;

export async function generateMetadata(props: PageProps<"/engines/[id]">): Promise<Metadata> {
  const e = getEngine((await props.params).id);
  return pageMeta(`${e.name} Formula 1 engines – RaceOS`, `${e.name} in Formula 1: every season, team, win and title.`);
}

export default async function EnginePage(props: PageProps<"/engines/[id]">) {
  const { id } = await props.params;
  const e = getEngine(id), row = getEngines().find((x) => x.id === id)!;
  const facts: [string, string | number][] = [["Years", row.from == null ? "–" : row.from === row.to ? row.from : `${row.from}–${row.to}`],
    ["Teams", row.teams], ["Wins", row.wins], ["Poles", row.poles], ["Constructors' titles", row.c_titles], ["Drivers' titles", row.d_titles]];
  return (
    <main className="wrap" data-section="engines">
      <div className="hero hero-text"><div>
        <div className="crumb"><a href="/engines/">Engines</a> <b>/ {e.name}</b></div>
        <h1><Flag cc={e.cc} />{e.name}</h1>
      </div></div>
      <dl className="facts">{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <section>
        <h2>Season by season</h2>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th className="n">Year</th><th>Teams</th><th className="n">Wins</th><th className="n">Poles</th><th>Titles</th></tr></thead>
          <tbody>{[...e.years].reverse().map((y) => (
            <tr key={y.year}>
              <td className="n"><a href={`/${y.year}/`}>{y.year}</a></td>
              <td>{y.teams.map((t, i) => <span key={t}>{i > 0 && ", "}<TeamBadge id={t} name={nameOf(t)} /> <a href={`/constructors/${t}/`}>{nameOf(t)}</a></span>)}</td>
              <td className="n">{y.wins || ""}</td><td className="n">{y.poles || ""}</td>
              <td>{y.c_title && <>Constructors&apos; with <a href={`/constructors/${y.c_title}/`}>{nameOf(y.c_title)}</a></>}
                {y.c_title && y.d_title && " · "}
                {y.d_title && <>Drivers&apos; with <Who id={y.d_title} name={nameOf(y.d_title)} cc={ccOf(y.d_title)} /></>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
    </main>
  );
}

import type { Metadata } from "next";
import Link from "next/link";
import PointsProgression from "@/components/charts/PointsProgression";
import { pageMeta } from "@/lib/data";
import { fmtDate } from "@/lib/format";
import { finishTone, getSeason, nameOf, seasonParams } from "@/lib/history";

export const dynamicParams = false;
export const generateStaticParams = seasonParams;

const fmtPts = (v: number | null) => (v == null ? "" : Number.isInteger(v) ? String(v) : v.toFixed(1));

export async function generateMetadata(props: PageProps<"/[year]">): Promise<Metadata> {
  const { year } = await props.params;
  const s = getSeason(Number(year));
  const champ = s.drivers.find((d) => d.champion);
  const done = s.calendar.filter((r) => r.run).length;
  const desc = champ
    ? `${nameOf(champ.driver)} won the ${year} title. Calendar, results and standings for all ${s.calendar.length} races.`
    : `${done} of ${s.calendar.length} races run. Calendar, results and standings.`;
  return pageMeta(`${year} Formula 1 season – RaceOS`, desc);
}

export default async function SeasonPage(props: PageProps<"/[year]">) {
  const { year } = await props.params;
  const s = getSeason(Number(year));
  const champ = s.drivers.find((d) => d.champion);
  const conChamp = s.constructors.find((c) => c.champion);
  const leader = s.drivers[0];
  const done = s.calendar.filter((r) => r.run).length;

  return (
    <main className="wrap">
      <div className="hero hero-text">
        <div>
          <div className="crumb">Season <b>/ {s.calendar.length} races</b>{done < s.calendar.length && <> / {done} run</>}</div>
          <h1>{year}</h1>
          <p className="lede">
            {champ ? <><Link href={`/drivers/${champ.driver}/`}>{nameOf(champ.driver)}</Link> champion</>
              : leader ? <><Link href={`/drivers/${leader.driver}/`}>{nameOf(leader.driver)}</Link> leads on {fmtPts(leader.pts)} points</> : "No results yet"}
            {conChamp && <>; <Link href={`/constructors/${conChamp.constructor}/`}>{nameOf(conChamp.constructor)}</Link> constructors&apos; champion</>}.
          </p>
        </div>
      </div>

      <section>
        <h2>Calendar</h2>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th className="n">Rd</th><th>Grand Prix</th><th className="hide-sm">Date</th><th className="hide-sm">Circuit</th><th>Winner</th></tr></thead>
          <tbody>
            {s.calendar.map((r) => (
              <tr key={r.round}>
                <td className="n">{r.round}</td>
                <td><Link href={`/${year}/${r.slug}/`}>{r.name}</Link></td>
                <td className="hide-sm mut">{fmtDate(r.date)}</td>
                <td className="hide-sm"><Link href={`/circuits/${r.circuit.id}/`}>{r.circuit.name}</Link></td>
                <td>{r.winner ? <Link href={`/drivers/${r.winner}/`}>{nameOf(r.winner)}</Link> : <span className="mut">Not run yet</span>}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </section>

      {s.drivers.length > 0 && (
        <section>
          <h2>Drivers&apos; championship</h2>
          <PointsProgression season={s} />
          <div className="scroll-x"><table className="standings">
            <thead><tr>
              <th className="n">Pos</th><th className="sticky">Driver</th><th className="n">Pts</th>
              {s.calendar.map((r) => <th key={r.round} className="n mut" title={r.name}>{r.round}</th>)}
            </tr></thead>
            <tbody>
              {s.drivers.map((d) => (
                <tr key={d.driver}>
                  <td className="n">{d.pos_text}</td>
                  <td className="sticky"><Link href={`/drivers/${d.driver}/`}>{nameOf(d.driver)}</Link></td>
                  <td className="n">{fmtPts(d.pts)}</td>
                  {d.finishes.map((f, k) => <td key={k} className={`n ${finishTone(f)}`}>{f ?? ""}</td>)}
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}

      {s.constructors.length > 0 && (
        <section>
          <h2>Constructors&apos; championship</h2>
          <div className="scroll-x"><table className="rounds">
            <thead><tr><th className="n">Pos</th><th>Constructor</th><th className="hide-sm">Engine</th><th className="n">Pts</th></tr></thead>
            <tbody>
              {s.constructors.map((c) => (
                <tr key={c.constructor}>
                  <td className="n">{c.pos_text}</td>
                  <td><Link href={`/constructors/${c.constructor}/`}>{nameOf(c.constructor)}</Link></td>
                  <td className="hide-sm mut">{c.engine ? nameOf(c.engine) : ""}</td>
                  <td className="n">{fmtPts(c.pts)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}
    </main>
  );
}

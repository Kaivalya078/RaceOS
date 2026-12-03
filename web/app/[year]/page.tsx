import type { Metadata } from "next";
import PointsProgression from "@/components/charts/PointsProgression";
import Flag from "@/components/Flag";
import TeamBadge, { Stripe } from "@/components/TeamBadge";
import { findRound, pageMeta } from "@/lib/data";
import { fmtDate } from "@/lib/format";
import { ccOf, finishTone, getSeason, getSeasons, nameOf, neighbours, seasonParams } from "@/lib/history";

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
  const years = getSeasons().map((x) => x.year);
  const [prev, next] = neighbours(years, s.year);
  const decades = [...new Set(years.map((y) => Math.floor(y / 10) * 10))];

  return (
    <main className="wrap" data-section="season">
      <div className="hero hero-text">
        <div>
          <div className="crumb">
            {prev && <a href={`/${prev}/`}>← {prev}</a>} <b>Season / {s.calendar.length} races</b>{done < s.calendar.length && <> / {done} run</>}{" "}
            {next && <a href={`/${next}/`}>{next} →</a>}
          </div>
          <h1>{year}</h1>
          <p className="lede">
            {champ ? <><a href={`/drivers/${champ.driver}/`}>{nameOf(champ.driver)}</a> champion</>
              : leader ? <><a href={`/drivers/${leader.driver}/`}>{nameOf(leader.driver)}</a> leads on {fmtPts(leader.pts)} points</> : "No results yet"}
            {conChamp && <>; <a href={`/constructors/${conChamp.constructor}/`}>{nameOf(conChamp.constructor)}</a> constructors&apos; champion</>}.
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
                <td><Flag cc={r.cc} /><a href={`/${year}/${r.slug}/`}>{r.name}</a>
                  {findRound(s.year, r.slug)?.sessions.includes("race") && (
                    <a className="tag live-tag" href={`/${s.year}/${r.slug}/race/replay/`}>Compare laps</a>)}</td>
                <td className="hide-sm mut">{fmtDate(r.date)}</td>
                <td className="hide-sm"><a href={`/circuits/${r.circuit.id}/`}>{r.circuit.name}</a></td>
                <td>{r.winner ? <><Flag cc={ccOf(r.winner)} /><a href={`/drivers/${r.winner}/`}>{nameOf(r.winner)}</a></>
                  : <span className="mut">Not run yet</span>}</td>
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
              <th aria-hidden /><th className="n">Pos</th><th className="sticky">Driver</th><th className="n">Pts</th>
              {s.calendar.map((r) => <th key={r.round} className="n mut" title={r.name}>{r.round}</th>)}
            </tr></thead>
            <tbody>
              {s.drivers.map((d) => (
                <tr key={d.driver}>
                  <Stripe id={d.team} />
                  <td className="n">{d.pos_text}</td>
                  <td className="sticky"><Flag cc={ccOf(d.driver)} /><a href={`/drivers/${d.driver}/`}>{nameOf(d.driver)}</a></td>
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
            <thead><tr><th aria-hidden /><th className="n">Pos</th><th>Constructor</th><th className="hide-sm">Engine</th><th className="n">Pts</th></tr></thead>
            <tbody>
              {s.constructors.map((c) => (
                <tr key={c.constructor}>
                  <Stripe id={c.constructor} />
                  <td className="n">{c.pos_text}</td>
                  <td><TeamBadge id={c.constructor} name={nameOf(c.constructor)} /> <a href={`/constructors/${c.constructor}/`}>{nameOf(c.constructor)}</a></td>
                  <td className="hide-sm mut">{c.engine ? nameOf(c.engine) : ""}</td>
                  <td className="n">{fmtPts(c.pts)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}
      <section>
        <h2 id="seasons">All seasons</h2>
        <dl className="years">
          {decades.map((d) => (
            <div key={d}><dt>{d}s</dt><dd>{years.filter((y) => y >= d && y < d + 10).map((y) => (
              <a key={y} href={`/${y}/`} className={y === s.year ? "on" : undefined} aria-current={y === s.year ? "page" : undefined}>{y}</a>
            ))}</dd></div>
          ))}
        </dl>
      </section>
    </main>
  );
}

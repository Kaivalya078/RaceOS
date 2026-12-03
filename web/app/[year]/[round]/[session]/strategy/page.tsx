import type { Metadata } from "next";
import Hero from "@/components/Hero";
import SessionNav from "@/components/SessionNav";
import Degradation, { type DegLine } from "@/components/charts/Degradation";
import StintTimeline from "@/components/charts/StintTimeline";
import { getLaps, getRound, getSummary, isQualiLike, isRaceLike, pageMeta, SESSION_LABEL, sessionParams, type SessionSlug } from "@/lib/data";
import { fmtDate, fmtLap } from "@/lib/format";
import { COMPOUND_COLOR, degradation, pitStops, stints } from "@/lib/stints";

export const dynamicParams = false;
export const generateStaticParams = () => sessionParams().filter((p) => !isQualiLike(p.session));

export async function generateMetadata(props: PageProps<"/[year]/[round]/[session]/strategy">): Promise<Metadata> {
  const { year, round, session } = await props.params;
  const s = getSummary(Number(year), round, session as SessionSlug);
  return pageMeta(`${s.name} ${SESSION_LABEL[s.session]} strategy – RaceOS`, s.story);
}

export default async function Strategy(props: PageProps<"/[year]/[round]/[session]/strategy">) {
  const { year, round, session: raw } = await props.params;
  const y = Number(year);
  const session = raw as SessionSlug;
  const r = getRound(y, round);
  const s = getSummary(y, round, session);
  const laps = getLaps(y, round, session);
  const order = [...s.results].sort((a, b) => (a.pos ?? 99) - (b.pos ?? 99));
  const race = isRaceLike(session);
  const st = stints(laps);
  const stops = pitStops(laps);
  const totalLaps = Math.max(1, ...laps.lap);
  const used = Object.keys(COMPOUND_COLOR).filter((c) => st.some((x) => x.compound === c));
  const deg: DegLine[] = used
    .map((compound) => ({ compound, points: degradation(laps, compound).filter((p) => p.n >= 3) }))
    .filter((l) => l.points.length > 1);

  return (
    <main className="wrap" data-section="season">
      <Hero
        crumb={<>Round {r.round} <b>/ {r.location}</b> / {SESSION_LABEL[session]}, {fmtDate(s.date)}</>}
        name={s.name} story={s.story} circuit={s.circuit} location={r.location}
      />
      <SessionNav year={y} round={round} session={session} view="strategy" />

      <section>
        <h2>Tyre stints</h2>
        <p className="sub">
          {race ? "Finishing order, top to bottom. Each bar is one set of tyres; the gaps are pit stops." : "Fastest lap order, top to bottom. Each bar is one run between visits to the garage."}
        </p>
        <p className="legend">
          {used.map((c) => <span key={c}><i style={{ background: COMPOUND_COLOR[c] }} />{c.toLowerCase()}</span>)}
        </p>
        <StintTimeline order={order.map((d) => d.code)} stints={st} stops={stops} totalLaps={totalLaps} />
      </section>

      {race && (
        <section>
          <h2>Pit stops</h2>
          <p className="sub">Pit lane time is entry to exit, so it includes the drive through the lane, not just the stop itself.</p>
          <div className="scroll-x">
            <table>
              <thead><tr><th>Driver</th><th className="n">Stops</th><th>Laps</th><th>Pit lane time</th></tr></thead>
              <tbody>
                {order.map((d) => {
                  const own = stops.filter((p) => p.code === d.code);
                  return (
                    <tr key={d.code}>
                      <td><span className="chip" style={{ background: d.color ?? "var(--gravel)" }} />{d.name ?? d.code}</td>
                      <td className="n">{own.length}</td>
                      <td>{own.map((p) => p.lap).join(", ") || <span className="mut">–</span>}</td>
                      <td>{own.map((p) => (p.duration_s != null ? fmtLap(p.duration_s) : "–")).join(", ") || <span className="mut">–</span>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {race && deg.length > 0 && (
        <section>
          <h2>Tyre wear</h2>
          <p className="sub">
            Median lap time on each compound by how many laps the tyre had done, across all drivers. Green-flag laps only, without
            pit laps or the first lap, and only where at least three laps were run. Cars get lighter as fuel burns, so a flat line
            still means the tyre was losing time.
          </p>
          <Degradation lines={deg} />
        </section>
      )}
    </main>
  );
}

import type { Metadata } from "next";
import Hero from "@/components/Hero";
import LapDelta from "@/components/LapDelta";
import SessionNav from "@/components/SessionNav";
import PaceChart, { type PaceDriver } from "@/components/charts/PaceChart";
import { getLaps, getRound, getSummary, isRaceLike, pageMeta, SESSION_LABEL, sessionParams, type SessionSlug } from "@/lib/data";
import { fmtDate, fmtLap } from "@/lib/format";
import { bestLaps } from "@/lib/laps";

export const dynamicParams = false;
export const generateStaticParams = sessionParams;

export async function generateMetadata(props: PageProps<"/[year]/[round]/[session]/laps">): Promise<Metadata> {
  const { year, round, session } = await props.params;
  const s = getSummary(Number(year), round, session as SessionSlug);
  return pageMeta(`${s.name} ${SESSION_LABEL[s.session]} lap times – RaceOS`, s.story);
}

export default async function LapTimes(props: PageProps<"/[year]/[round]/[session]/laps">) {
  const { year, round, session: raw } = await props.params;
  const y = Number(year);
  const session = raw as SessionSlug;
  const r = getRound(y, round);
  const s = getSummary(y, round, session);
  const laps = getLaps(y, round, session);
  const order = [...s.results].sort((a, b) => (a.pos ?? 99) - (b.pos ?? 99));
  const meta = Object.fromEntries(order.map((d) => [d.code, d]));

  const teamSeen = new Set<string>();
  const pace: PaceDriver[] = order.map((d) => {
    const dashed = teamSeen.has(d.team ?? d.code);
    teamSeen.add(d.team ?? d.code);
    const own: PaceDriver["laps"] = [];
    laps.driver.forEach((code, i) => {
      const t = laps.time[i];
      if (code === d.code && t != null) own.push([laps.lap[i], t, laps.pit_in[i] != null || laps.pit_out[i] != null ? 1 : 0]);
    });
    return { code: d.code, color: d.color ?? "#8b8f94", dashed, laps: own };
  }).filter((d) => d.laps.length);
  const neutralised = [...new Set(laps.lap.filter((_, i) => /[467]/.test(laps.track_status[i] ?? "")))].sort((a, b) => a - b);

  const best = bestLaps(laps).filter((b) => b.best != null);
  const top = (k: "s1" | "s2" | "s3" | "best" | "theoretical") => Math.min(...best.map((b) => b[k] ?? Infinity));
  const tops = { s1: top("s1"), s2: top("s2"), s3: top("s3"), best: top("best"), theoretical: top("theoretical") };
  const cell = (v: number | null, k: keyof typeof tops) =>
    <td className={`n${v === tops[k] ? " best" : ""}`}>{v != null ? fmtLap(v) : <span className="mut">–</span>}</td>;

  return (
    <main className="wrap" data-section="season">
      <Hero
        crumb={<>Round {r.round} <b>/ {r.location}</b> / {SESSION_LABEL[session]}, {fmtDate(s.date)}</>}
        name={s.name} story={s.story} circuit={s.circuit} location={r.location}
      />
      <SessionNav year={y} round={round} session={session} view="laps" />

      <section>
        <h2>Lap time, lap by lap</h2>
        <p className="sub">
          Pick drivers to compare. Hollow dots are pit laps{neutralised.length ? ", shaded laps ran under the safety car or virtual safety car" : ""}.
          Laps more than 10% off the session&apos;s fastest are left off the scale.
        </p>
        <PaceChart drivers={pace} neutralised={neutralised} totalLaps={Math.max(1, ...laps.lap)}
          connect={isRaceLike(session)} initial={pace.slice(0, 5).map((d) => d.code)} />
      </section>

      <section>
        <h2>Best laps and sectors</h2>
        <p className="sub">
          Valid laps only. Theoretical best adds up each driver&apos;s best three sectors, even when they came on different laps.
          The quickest time in each column is in bold.
        </p>
        <div className="scroll-x">
          <table>
            <thead>
              <tr><th className="n">Pos</th><th>Driver</th><th className="n">Best lap</th><th className="n">Sector 1</th>
                <th className="n">Sector 2</th><th className="n">Sector 3</th><th className="n">Theoretical</th><th className="n">Time left</th></tr>
            </thead>
            <tbody>
              {best.map((b, i) => (
                <tr key={b.code}>
                  <td className="n">{i + 1}</td>
                  <td><span className="chip" style={{ background: meta[b.code]?.color ?? "var(--gravel)" }} />{meta[b.code]?.name ?? b.code}</td>
                  {cell(b.best, "best")}{cell(b.s1, "s1")}{cell(b.s2, "s2")}{cell(b.s3, "s3")}{cell(b.theoretical, "theoretical")}
                  <td className="n mut">{b.best != null && b.theoretical != null ? (b.best - b.theoretical).toFixed(3) : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Driver against driver</h2>
        <LapDelta laps={laps} options={order.map((d) => ({ code: d.code, name: d.name ?? d.code, color: d.color ?? "#8b8f94" }))} />
      </section>
    </main>
  );
}

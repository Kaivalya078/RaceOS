import type { Metadata } from "next";
import Hero from "@/components/Hero";
import SessionNav from "@/components/SessionNav";
import Replay from "@/components/replay/Replay";
import { getRound, getSummary, pageMeta, SESSION_LABEL, sessionParams, type SessionSlug } from "@/lib/data";
import { fmtDate } from "@/lib/format";

export const dynamicParams = false;
export const generateStaticParams = sessionParams;

export async function generateMetadata(props: PageProps<"/[year]/[round]/[session]/replay">): Promise<Metadata> {
  const { year, round, session } = await props.params;
  const s = getSummary(Number(year), round, session as SessionSlug);
  return pageMeta(`${s.name} ${SESSION_LABEL[s.session]}: compare laps – RaceOS`, s.story);
}

export default async function ReplayPage(props: PageProps<"/[year]/[round]/[session]/replay">) {
  const { year, round, session: raw } = await props.params;
  const y = Number(year);
  const session = raw as SessionSlug;
  const r = getRound(y, round);
  const s = getSummary(y, round, session);
  const withLap = new Set(s.drivers.filter((d) => d.fastest).map((d) => d.code));
  const order = [...s.results].sort((a, b) => (a.pos ?? 99) - (b.pos ?? 99)).filter((d) => withLap.has(d.code));
  const drivers = order.map((d) => ({ code: d.code, name: d.name ?? d.code, color: d.color ?? "#8b8f94" }));

  return (
    <main className="wrap" data-section="season">
      <Hero
        crumb={<>Round {r.round} <b>/ {r.location}</b> / {SESSION_LABEL[session]}, {fmtDate(s.date)}</>}
        name={s.name} story={s.story} circuit={s.circuit} location={r.location}
      />
      <SessionNav year={y} round={round} session={session} view="replay" />
      <section>
        <h2>Fastest laps, side by side</h2>
        <p className="sub">
          Each driver&apos;s fastest lap of the session, started together. Track width and kerb lengths are drawn to scale
          estimates; the racing lines are real. Timing data puts each lap&apos;s start to within about a tenth of a second, so
          treat smaller gaps as a dead heat.
        </p>
        {drivers.length >= 2
          ? <Replay dataPath={`/data/${y}/${round}/${session}`} title={`${s.name} · ${SESSION_LABEL[session]}`}
              drivers={drivers} defaults={[drivers[0].code, drivers[1].code]} corners={s.circuit.corners} rotation={s.circuit.rotation} />
          : <p className="mut">Not enough lap telemetry in this session for a replay.</p>}
      </section>
    </main>
  );
}

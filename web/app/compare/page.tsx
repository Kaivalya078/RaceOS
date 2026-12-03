import ComparePicker, { type Opt } from "@/components/ComparePicker";
import { getIndex, headlineSession, pageMeta, SESSION_LABEL } from "@/lib/data";

export const metadata = pageMeta("Compare laps – replay two drivers' fastest laps – RaceOS",
  "Pick any 2025–26 race weekend and session and replay two drivers' fastest laps side by side.");

export default function Compare() {
  const options: Opt[] = getIndex().seasons.map((s) => ({
    year: s.year,
    rounds: s.rounds.filter((r) => r.sessions.length).map((r) => ({
      slug: r.slug, name: r.name, sessions: r.sessions.map((x) => ({ slug: x, label: SESSION_LABEL[x] })),
    })),
  })).filter((s) => s.rounds.length);
  const last = options.at(-1)!, lastRound = getIndex().seasons.find((s) => s.year === last.year)!.rounds
    .filter((r) => r.sessions.length).at(-1)!;
  return (
    <main className="wrap" data-section="compare">
      <div className="hero hero-text"><div>
        <div className="crumb">Compare laps <b>/ 2025–{last.year}</b> / fastest laps side by side</div>
        <h1>Compare laps</h1>
        <p className="lede">Pick a race weekend, a session and two drivers, and watch their fastest laps run together.</p>
      </div></div>
      <section>
        <ComparePicker options={options} initial={{ y: last.year, r: lastRound.slug, s: headlineSession(lastRound) }} />
        <p className="sub" style={{ marginTop: 12 }}>
          Track width and kerb lengths are drawn to scale estimates; the racing lines are real. Timing data puts each
          lap&apos;s start to within about a tenth of a second, so treat smaller gaps as a dead heat.
        </p>
      </section>
    </main>
  );
}

import { familyName, isQualiLike, isRaceLike, type Summary } from "@/lib/data";
import { fmtLap } from "@/lib/format";

/** The headline numbers of a session, as a row of term/value pairs. */
export default function Facts({ summary, lapsRun }: { summary: Summary; lapsRun: number }) {
  const { facts: f, results, session } = summary;
  const by = (code?: string | null) => results.find((r) => r.code === code);
  const name = (code?: string | null) => (code ? familyName(by(code)?.name, code) : "–");
  const items: [string, React.ReactNode][] = [];

  if (isRaceLike(session)) {
    items.push(
      ["Winner", <>{name(f.winner)} <small>{by(f.winner)?.team}</small></>],
      ["Pole", <>{name(f.pole)} {f.pole && <small>{f.pole === f.winner ? "converted" : `finished ${by(f.pole)?.classified ?? "–"}`}</small>}</>],
      ["Winning margin", f.margin_s != null ? `${f.margin_s.toFixed(3)} s` : "–"],
      ["Most places gained", f.most_gained ? <>{f.most_gained.code} <small>{f.most_gained.grid} → {f.most_gained.pos}</small></> : "–"],
      ["Most places lost", f.most_lost ? <>{f.most_lost.code} <small>{f.most_lost.grid} → {f.most_lost.pos}</small></> : "–"],
    );
  } else {
    const lead = isQualiLike(session) ? f.pole : f.fastest;
    const r = by(lead);
    const best = isQualiLike(session) ? (r?.q3 ?? r?.q2 ?? r?.q1) : r?.time;
    items.push(
      [isQualiLike(session) ? "Pole" : "Fastest", <>{name(lead)} <small>{r?.team}</small></>],
      [isQualiLike(session) ? "Pole lap" : "Fastest lap", best != null ? fmtLap(best) : "–"],
      ["Gap to second", f.gap_s != null ? `${f.gap_s.toFixed(3)} s` : "–"],
      ["Laps run", String(lapsRun)],
    );
  }

  return (
    <dl className="facts">
      {items.map(([t, v]) => <div key={t}><dt>{t}</dt><dd>{v}</dd></div>)}
    </dl>
  );
}

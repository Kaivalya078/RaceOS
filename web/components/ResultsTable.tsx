import { isQualiLike, isRaceLike, type ResultRow, type SessionSlug } from "@/lib/data";
import { fmtGap, fmtLap } from "@/lib/format";
import { gainedLost, started } from "@/lib/positions";

export type PracticeExtra = Record<string, { compound: string | null; laps: number }>;

const Driver = ({ r }: { r: ResultRow }) => (
  <td><span className="chip" style={{ background: r.color ?? "var(--gravel)" }} />{r.name ?? r.code}</td>
);

/** Classification: race/sprint finishing order, qualifying Q1–Q3, or practice fastest laps. */
export default function ResultsTable({ results, session, practice }: {
  results: ResultRow[]; session: SessionSlug; practice?: PracticeExtra;
}) {
  const rows = [...results].sort((a, b) => (a.pos ?? 99) - (b.pos ?? 99));

  if (isRaceLike(session)) {
    const moves = Object.fromEntries(gainedLost(results).map((m) => [m.code, m.delta])); // same numbers as the chart
    return (
      <table>
        <thead><tr><th className="n">Pos</th><th>Driver</th><th className="n">Grid</th><th className="n">+/−</th><th className="n">Time</th><th className="n">Pts</th></tr></thead>
        <tbody>
          {rows.map((r, i) => {
            const grid = !started(r) ? "DNS" : r.grid && r.grid > 0 ? r.grid : "Pit";
            const classified = /^\d+$/.test(r.classified ?? "");
            const d: number | null = moves[r.code] ?? null;
            const time = i === 0 && r.time != null ? fmtLap(r.time)
              : r.status === "Finished" && r.time != null ? fmtGap(r.time) : r.status ?? "";
            return (
              <tr key={r.code}>
                <td className="n">{classified ? r.pos : <span className="mut">{r.classified}</span>}</td>
                <Driver r={r} />
                <td className="n mut">{grid}</td>
                <td className={`n ${d && d > 0 ? "up" : d && d < 0 ? "dn" : "mut"}`}>{d == null ? "" : d > 0 ? `+${d}` : d < 0 ? `−${-d}` : "0"}</td>
                <td className={`n ${r.status === "Finished" || i === 0 ? "" : "mut"}`}>{time}</td>
                <td className="n">{r.pts ? r.pts : ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    );
  }

  if (isQualiLike(session)) {
    const best = (r: ResultRow) => r.q3 ?? r.q2 ?? r.q1;
    const pole = best(rows[0]);
    const q = (v: number | null) => <td className="n">{v != null ? fmtLap(v) : <span className="mut">–</span>}</td>;
    return (
      <table>
        <thead><tr><th className="n">Pos</th><th>Driver</th><th className="n">Q1</th><th className="n">Q2</th><th className="n">Q3</th><th className="n">Gap</th></tr></thead>
        <tbody>
          {rows.map((r, i) => {
            const b = best(r);
            return (
              <tr key={r.code}>
                <td className="n">{r.pos}</td>
                <Driver r={r} />
                {q(r.q1)}{q(r.q2)}{q(r.q3)}
                <td className="n mut">{i > 0 && b != null && pole != null ? fmtGap(b - pole) : ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    );
  }

  const lead = rows[0]?.time;
  return (
    <table>
      <thead><tr><th className="n">Pos</th><th>Driver</th><th className="n">Fastest lap</th><th className="n">Gap</th><th>Tyre</th><th className="n">Laps</th></tr></thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={r.code}>
            <td className="n">{r.pos}</td>
            <Driver r={r} />
            <td className="n">{r.time != null ? fmtLap(r.time) : <span className="mut">No time</span>}</td>
            <td className="n mut">{i > 0 && r.time != null && lead != null ? fmtGap(r.time - lead) : ""}</td>
            <td className="mut">{practice?.[r.code]?.compound?.toLowerCase() ?? ""}</td>
            <td className="n mut">{practice?.[r.code]?.laps ?? ""}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

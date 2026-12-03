import type { HDriver } from "@/lib/history";

const W = 1100, H = 240, L = 34, R = 1086, T = 10, B = 196, DNF = 222;

/** Every race of a career left to right: finishing position as a dot (wins in kerb red), non-finishes on a
 *  separate bottom row. Season boundaries are faint rules with the year. */
export default function FinishChart({ results }: { results: HDriver["results"] }) {
  if (results.length < 2) return null;
  const maxPos = Math.min(30, Math.max(10, ...results.map((r) => r.pos ?? 0)));
  const x = (i: number) => L + (i * (R - L)) / (results.length - 1);
  const y = (p: number) => T + ((Math.min(p, maxPos) - 1) * (B - T)) / (maxPos - 1);
  const starts = results.map((r, i) => (i === 0 || r.year !== results[i - 1].year ? i : -1)).filter((i) => i >= 0);
  const every = Math.ceil(starts.length / 14);

  return (
    <div className="scroll-x"><svg className="bump" viewBox={`0 0 ${W} ${H + 20}`} role="img" aria-label="Finishing position in every race">
      {starts.map((i, k) => (
        <g key={i}>
          <line x1={x(i)} x2={x(i)} y1={T} y2={DNF} className="gl" />
          {k % every === 0 && <text x={x(i) + 3} y={H + 14} className="ax" textAnchor="start">{results[i].year}</text>}
        </g>
      ))}
      {[1, 10, 20].filter((p) => p <= maxPos).map((p) => <text key={p} x={L - 8} y={y(p) + 4} className="ax" textAnchor="end">{p}</text>)}
      <text x={L - 8} y={DNF + 4} className="ax" textAnchor="end">DNF</text>
      {results.map((r, i) => (
        <circle key={i} cx={x(i)} cy={r.pos ? y(r.pos) : DNF} r={r.pos === 1 ? 3.4 : 2.4}
          fill={r.pos === 1 ? "var(--kerb)" : r.pos && r.pos <= 3 ? "var(--paint)" : "var(--gravel)"} opacity={r.pos ? 0.95 : 0.5}>
          <title>{`${r.year} round ${r.round}: ${r.pos_text}`}</title>
        </circle>
      ))}
    </svg></div>
  );
}

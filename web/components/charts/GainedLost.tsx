import type { Delta } from "@/lib/positions";

const ROW = 19, W = 420, LABEL = 44, MID = LABEL + (W - LABEL - 40) / 2;

/** Places gained and lost from grid to finish, one bar per classified driver. */
export default function GainedLost({ deltas }: { deltas: Delta[] }) {
  if (!deltas.length) return null;
  const max = Math.max(1, ...deltas.map((d) => Math.abs(d.delta)));
  const k = (W - LABEL - 40) / 2 / max;
  return (
    <svg className="gainlost" viewBox={`0 0 ${W} ${deltas.length * ROW + 4}`} role="img" aria-label="Places gained and lost">
      <line x1={MID} x2={MID} y1={0} y2={deltas.length * ROW} className="gl" />
      {deltas.map((d, i) => {
        const yy = i * ROW + 2;
        const w = Math.abs(d.delta) * k;
        const x0 = d.delta >= 0 ? MID : MID - w;
        return (
          <g key={d.code}>
            <text x={0} y={yy + 12} className="gc">{d.code}</text>
            {d.delta !== 0 && <rect x={x0} y={yy + 2} width={w} height={ROW - 6} fill={d.delta > 0 ? "var(--gain)" : "var(--loss)"} />}
            <text x={d.delta >= 0 ? MID + w + 6 : MID - w - 6} y={yy + 12} className="gv" textAnchor={d.delta >= 0 ? "start" : "end"}>
              {d.delta > 0 ? `+${d.delta}` : d.delta === 0 ? "0" : `−${-d.delta}`}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

import { fmtLap } from "@/lib/format";
import { compoundColor } from "@/lib/stints";

export type DegLine = { compound: string; points: { tyreAge: number; median: number }[] };

const W = 1100, H = 340, L = 70, R = 1080, T = 10, B = 310, AX = 52;
const tick = (t: number) => `${Math.floor(t / 60)}:${(t % 60).toFixed(t % 1 ? 1 : 0).padStart(t % 1 ? 4 : 2, "0")}`;

/** Median lap time against tyre age, one line per compound. */
export default function Degradation({ lines }: { lines: DegLine[] }) {
  const all = lines.flatMap((l) => l.points);
  if (!all.length) return null;
  const maxAge = Math.max(...all.map((p) => p.tyreAge));
  const lo = Math.floor(Math.min(...all.map((p) => p.median)) - 0.3);
  const hi = Math.ceil(Math.max(...all.map((p) => p.median)) + 0.3);
  const x = (a: number) => L + ((a - 1) * (R - L)) / Math.max(1, maxAge - 1);
  const y = (t: number) => T + ((t - lo) * (B - T)) / Math.max(1, hi - lo);
  const step = hi - lo > 8 ? 2 : hi - lo > 4 ? 1 : 0.5;
  const yTicks = Array.from({ length: Math.floor((hi - lo) / step) + 1 }, (_, i) => lo + i * step);
  const ageTicks = [1, ...Array.from({ length: Math.floor(maxAge / 5) }, (_, i) => (i + 1) * 5).filter((a) => a < maxAge - 1), maxAge];
  return (
    <div>
      <p className="legend">
        {lines.map((l) => <span key={l.compound}><i style={{ background: compoundColor(l.compound) }} />{l.compound.toLowerCase()}</span>)}
      </p>
      <div className="scroll-x"><svg className="pace" viewBox={`0 0 ${W} ${H + 10}`} role="img" aria-label="Median lap time by tyre age">
        {yTicks.map((t) => (
          <g key={t}>
            <line x1={AX + 6} x2={R} y1={y(t)} y2={y(t)} className="gl" />
            <text x={AX} y={y(t) + 4} className="ax" textAnchor="end">{tick(t)}</text>
          </g>
        ))}
        {ageTicks.map((a) => <text key={a} x={x(a)} y={B + 22} className="ax">{a}</text>)}
        {lines.map((l) => (
          <g key={l.compound}>
            <polyline fill="none" stroke={compoundColor(l.compound)} strokeWidth={1.8}
              points={l.points.map((p) => `${x(p.tyreAge).toFixed(1)},${y(p.median).toFixed(1)}`).join(" ")} />
            {l.points.map((p) => (
              <circle key={p.tyreAge} cx={x(p.tyreAge)} cy={y(p.median)} r={2.6} fill={compoundColor(l.compound)}>
                <title>{`${l.compound.toLowerCase()}, lap ${p.tyreAge} of the tyre: ${fmtLap(p.median)}`}</title>
              </circle>
            ))}
          </g>
        ))}
      </svg></div>
      <p className="sub">Tyre age in laps</p>
    </div>
  );
}

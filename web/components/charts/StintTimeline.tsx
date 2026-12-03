import { compoundColor, type PitStop, type Stint } from "@/lib/stints";
import { fmtLap } from "@/lib/format";

const ROW = 20, L = 44, R = 1080, W = 1100;

/** One row per driver, one bar per stint, coloured by compound. Ticks mark pit entries. */
export default function StintTimeline({ order, stints, stops, totalLaps }: {
  order: string[]; stints: Stint[]; stops: PitStop[]; totalLaps: number;
}) {
  const rows = order.filter((c) => stints.some((s) => s.code === c));
  const x = (lap: number) => L + ((lap - 1) * (R - L)) / Math.max(1, totalLaps);
  const lapTicks = [1, ...Array.from({ length: Math.floor(totalLaps / 10) }, (_, i) => (i + 1) * 10).filter((t) => t < totalLaps - 2), totalLaps];
  const H = rows.length * ROW;
  return (
    <div className="scroll-x"><svg className="stints" viewBox={`0 0 ${W} ${H + 24}`} role="img" aria-label="Tyre stints by driver">
      {lapTicks.map((t) => <line key={t} x1={x(t)} x2={x(t)} y1={0} y2={H} className="gl" />)}
      {lapTicks.map((t) => <text key={`t${t}`} x={x(t)} y={H + 18} className="ax">{t}</text>)}
      {rows.map((code, i) => (
        <g key={code}>
          <text x={0} y={i * ROW + 14} className="gc">{code}</text>
          {stints.filter((s) => s.code === code).map((s) => (
            <rect key={s.stint} x={x(s.from) + 1} y={i * ROW + 3} width={Math.max(2, x(s.to + 1) - x(s.from) - 2)} height={ROW - 6}
              fill={compoundColor(s.compound)}>
              <title>{`${code} stint ${s.stint}: ${s.compound.toLowerCase()}, laps ${s.from}–${s.to}`}</title>
            </rect>
          ))}
          {stops.filter((p) => p.code === code).map((p) => (
            <line key={p.lap} x1={x(p.lap + 1)} x2={x(p.lap + 1)} y1={i * ROW + 1} y2={i * ROW + ROW - 1} className="pitmark">
              <title>{`${code} pitted on lap ${p.lap}${p.duration_s != null ? `, ${fmtLap(p.duration_s)} in the pit lane` : ""}`}</title>
            </line>
          ))}
        </g>
      ))}
    </svg></div>
  );
}

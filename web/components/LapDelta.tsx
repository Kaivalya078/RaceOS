"use client";
import { useState } from "react";
import type { Laps } from "@/lib/data";
import { lapDelta } from "@/lib/laps";

type Opt = { code: string; name: string; color: string };
const W = 1100, H = 240, L = 64, R = 1080, T = 10, B = 220;

/** Lap-by-lap time difference between two drivers. Pit-stop laps are clipped at ±3 s so they don't flatten the rest. */
export default function LapDelta({ laps, options }: { laps: Laps; options: Opt[] }) {
  const [a, setA] = useState(options[0]?.code ?? "");
  const [b, setB] = useState(options[1]?.code ?? "");
  const rows = lapDelta(laps, a, b);
  const A = options.find((o) => o.code === a), Bd = options.find((o) => o.code === b);
  const total = rows.reduce((s, r) => s + r.delta, 0);
  const bColor = Bd?.color === A?.color ? "var(--paint)" : Bd?.color; // team-mates share a colour
  const span = Math.min(3, Math.max(0.5, ...rows.map((r) => Math.abs(r.delta))));
  const lastLap = Math.max(1, ...rows.map((r) => r.lap));
  const x = (lap: number) => L + ((lap - 1) * (R - L)) / Math.max(1, lastLap - 1);
  const mid = (T + B) / 2;
  const y = (v: number) => mid - (Math.max(-span, Math.min(span, v)) * (B - T)) / 2 / span;
  const bw = Math.max(2, ((R - L) / lastLap) * 0.6);

  const pick = (value: string, set: (v: string) => void, label: string) => (
    <label>{label}{" "}
      <select value={value} onChange={(e) => set(e.target.value)}>
        {options.map((o) => <option key={o.code} value={o.code}>{o.name}</option>)}
      </select>
    </label>
  );

  return (
    <div>
      <div className="pickers">{pick(a, setA, "Compare")}{pick(b, setB, "with")}</div>
      {rows.length === 0 || a === b ? (
        <p className="sub">Pick two different drivers who both set lap times.</p>
      ) : (
        <>
          <p className="sub">
            Bars above the line are laps {A?.name} was faster.{" "}
            {`Over ${rows.length} laps they both completed, ${Math.abs(total).toFixed(3)} seconds ${total >= 0 ? `in ${A?.name}'s` : `in ${Bd?.name}'s`} favour.`}
          </p>
          <div className="scroll-x"><svg className="pace" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Lap time difference, ${a} and ${b}`}>
            <line x1={L} x2={R} y1={mid} y2={mid} className="gl" />
            <text x={L - 8} y={y(span) + 10} className="ax" textAnchor="end">{`+${span.toFixed(1)} s`}</text>
            <text x={L - 8} y={y(-span)} className="ax" textAnchor="end">{`−${span.toFixed(1)} s`}</text>
            {rows.map((r) => (
              <rect key={r.lap} x={x(r.lap) - bw / 2} width={bw} y={Math.min(y(r.delta), mid)} height={Math.abs(y(r.delta) - mid)}
                fill={r.delta >= 0 ? A?.color : bColor} opacity={0.85}>
                <title>{`Lap ${r.lap}: ${r.delta >= 0 ? a : b} ${Math.abs(r.delta).toFixed(3)} s quicker`}</title>
              </rect>
            ))}
          </svg></div>
        </>
      )}
    </div>
  );
}

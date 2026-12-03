"use client";
import { useState } from "react";
import { fmtLap } from "@/lib/format";

export type PaceDriver = { code: string; color: string; dashed: boolean; laps: [lap: number, time: number, pit: 0 | 1][] };

const W = 1100, H = 380, L = 70, R = 1080, T = 10, B = 350, AX = 52;
const tick = (t: number) => `${Math.floor(t / 60)}:${(t % 60).toFixed(t % 1 ? 1 : 0).padStart(t % 1 ? 4 : 2, "0")}`;

/** Lap time per lap for the chosen drivers. Pit laps are hollow; safety-car laps are shaded. */
export default function PaceChart({ drivers, neutralised, totalLaps, connect, initial }: {
  drivers: PaceDriver[]; neutralised: number[]; totalLaps: number; connect: boolean; initial: string[];
}) {
  const [on, setOn] = useState<string[]>(initial);
  const shown = drivers.filter((d) => on.includes(d.code));
  const fastest = Math.min(...drivers.flatMap((d) => d.laps.map((l) => l[1])));
  const cap = fastest * 1.1; // in/out laps and safety-car laps would flatten everything else
  const times = shown.flatMap((d) => d.laps.map((l) => l[1]).filter((t) => t <= cap));
  const lo = Math.floor((times.length ? Math.min(...times) : fastest) - 0.5);
  const hi = Math.ceil((times.length ? Math.max(...times) : cap) + 0.5);
  const x = (lap: number) => L + ((lap - 1) * (R - L)) / Math.max(1, totalLaps - 1);
  const y = (t: number) => T + ((t - lo) * (B - T)) / Math.max(1, hi - lo);
  const step = hi - lo > 8 ? 2 : hi - lo > 4 ? 1 : 0.5;
  const yTicks = Array.from({ length: Math.floor((hi - lo) / step) + 1 }, (_, i) => lo + i * step);
  const lapTicks = [1, ...Array.from({ length: Math.floor(totalLaps / 10) }, (_, i) => (i + 1) * 10).filter((t) => t < totalLaps - 2), totalLaps];
  const band = (R - L) / Math.max(1, totalLaps - 1);
  const toggle = (c: string) => setOn((s) => (s.includes(c) ? s.filter((x) => x !== c) : [...s, c]));

  return (
    <div>
      <div className="pickers" role="group" aria-label="Drivers shown">
        {drivers.map((d) => (
          <button key={d.code} type="button" aria-pressed={on.includes(d.code)} onClick={() => toggle(d.code)}
            style={{ borderColor: on.includes(d.code) ? d.color : undefined }}>
            {d.code}
          </button>
        ))}
      </div>
      <div className="scroll-x"><svg className="pace" viewBox={`0 0 ${W} ${H + 20}`} role="img" aria-label="Lap times by lap">
        {neutralised.map((lap) => (
          <rect key={lap} x={x(lap) - band / 2} y={T} width={band} height={B - T} className="sc" />
        ))}
        {yTicks.map((t) => (
          <g key={t}>
            <line x1={AX + 6} x2={R} y1={y(t)} y2={y(t)} className="gl" />
            <text x={AX} y={y(t) + 4} className="ax" textAnchor="end">{tick(t)}</text>
          </g>
        ))}
        {lapTicks.map((t) => <text key={t} x={x(t)} y={B + 20} className="ax">{t}</text>)}
        {shown.map((d) => {
          const pts = d.laps.filter((l) => l[1] <= cap);
          return (
            <g key={d.code}>
              {connect && (
                <polyline fill="none" stroke={d.color} strokeWidth={1.4} opacity={0.7} strokeDasharray={d.dashed ? "6 4" : undefined}
                  points={pts.filter((l) => !l[2]).map((l) => `${x(l[0]).toFixed(1)},${y(l[1]).toFixed(1)}`).join(" ")} />
              )}
              {pts.map(([lap, t, pit]) => (
                <circle key={lap} cx={x(lap)} cy={y(t)} r={pit ? 4 : 2.6} fill={pit ? "var(--tarmac)" : d.color} stroke={d.color} strokeWidth={1.4}>
                  <title>{`${d.code} lap ${lap}: ${fmtLap(t)}${pit ? " (pit)" : ""}`}</title>
                </circle>
              ))}
            </g>
          );
        })}
      </svg></div>
    </div>
  );
}

import { fmtLap } from "@/lib/format";
import { ink } from "./draw";

export type HudDriver = { code: string; name: string; color: string; lapTime: number; lapNumber: number };

/** Gap panel (top left) and driver cards (bottom right). Live values are written by Replay via data-hud hooks. */
export function GapPanel({ title, a, b }: { title: string; a: HudDriver; b: HudDriver }) {
  return (
    <div className="rp-panel rp-gap">
      <div className="rp-lbl">{title}</div>
      <div className="rp-vs"><span style={{ color: a.color }}>{a.code}</span><span className="x">vs</span><span style={{ color: b.color }}>{b.code}</span></div>
      {[a, b].map((d) => (
        <div className="rp-row" key={d.code}>
          <span className="sw" style={{ background: d.color }} /><b style={{ color: d.color }}>{d.code}</b>
          <span>{fmtLap(d.lapTime)}</span><span className="ln">Lap {d.lapNumber}</span>
        </div>
      ))}
      <div className="rp-lbl rp-sp">Lap clock <span data-hud="clock" className="rp-clock" /></div>
      <div className="rp-lbl rp-sp">Gap</div>
      <div data-hud="gap" className="rp-big">0.000</div>
      <div data-hud="ahead" className="rp-ahead" />
    </div>
  );
}

export function DriverCards({ drivers }: { drivers: HudDriver[] }) {
  return (
    <div className="rp-panel rp-cards">
      {drivers.map((d, k) => (
        <div className="rp-card" key={d.code}>
          <div className="tag" style={{ background: d.color, color: ink(d.color) }}><span>{d.name}</span></div>
          <div className="body">
            <div className="rp-spd"><span data-hud={`spd${k}`}>0</span><small> km/h</small></div>
            <div className="rp-gear" data-hud={`gear${k}`} aria-label="Gear">N</div>
          </div>
          <div className="bar"><i data-hud={`thr${k}`} className="thr" /></div>
          <div className="bar"><i data-hud={`brk${k}`} className="brk" /></div>
          <div className="barl"><span>Throttle / brake</span><span data-hud={`thrv${k}`} /></div>
        </div>
      ))}
    </div>
  );
}

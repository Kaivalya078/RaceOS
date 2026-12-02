"use client";
import gsap from "gsap";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import type { Corner, Telemetry } from "@/lib/data";
import { fmtLap } from "@/lib/format";
import { gapAt, headingAt, miniSectorWinners, pinToLine, posAt, prepareLap, sampleAt, stepAt, tAtDist, type Lap } from "@/lib/replay/math";
import { buildTrack } from "@/lib/replay/track";
import { drawCar, drawLabels, drawMini, drawTrack, drawTraces, drawTrail, TRACE_PAD, trackPaths, type Car } from "./draw";
import { DriverCards, GapPanel, type HudDriver } from "./Hud";
import MiniMap from "./MiniMap";
import Traces from "./Traces";

export type Pickable = { code: string; name: string; color: string };

type Loaded = { a: Lap; b: Lap; codes: [string, string] };
type Sim = { T: number; rate: number; playing: boolean; full: boolean; seek: number | null };

const RATES = [0.25, 0.5, 1, 2];
const PAINT = "#e8e4da";

/** Two drivers' fastest laps, replayed side by side under a chase camera. */
export default function Replay({ dataPath, title, drivers, defaults, corners, rotation }: {
  dataPath: string; title: string; drivers: Pickable[]; defaults: [string, string]; corners: Corner[]; rotation: number;
}) {
  const [codes, setCodes] = useState<[string, string]>(defaults);
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [rate, setRate] = useState(1);
  const [full, setFull] = useState(false);
  const started = useRef(false);
  const sim = useRef<Sim>({ T: 0, rate: 1, playing: false, full: false, seek: null });
  const root = useRef<HTMLDivElement>(null);
  const view = useRef<HTMLCanvasElement>(null);
  const mini = useRef<HTMLCanvasElement>(null);
  const traces = useRef<HTMLCanvasElement>(null);
  const scrub = useRef<HTMLInputElement>(null);
  const lights = useRef<HTMLDivElement>(null);
  const seekFromTrace = useRef<(f: number) => void>(() => {});

  // ?a=VER&b=NOR, invalid codes fall back to the defaults
  useEffect(() => {
    const q = new URLSearchParams(location.search), ok = (c: string | null) => c && drivers.some((d) => d.code === c) ? c : null;
    const a = ok(q.get("a")) ?? defaults[0], b = ok(q.get("b")) ?? (a === defaults[1] ? defaults[0] : defaults[1]);
    if (a !== b && (a !== codes[0] || b !== codes[1])) setCodes([a, b]); // eslint-disable-line react-hooks/set-state-in-effect
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const pick = (k: 0 | 1, code: string) => {
    const next: [string, string] = k === 0 ? [code, codes[1] === code ? codes[0] : codes[1]] : [codes[0] === code ? codes[1] : codes[0], code];
    setCodes(next);
    const q = new URLSearchParams(location.search);
    q.set("a", next[0]); q.set("b", next[1]);
    history.replaceState(null, "", `?${q}`);
  };

  useEffect(() => {
    let live = true;
    const get = (c: string) => fetch(`${dataPath}/tel/${c}.json`).then((r) => {
      if (!r.ok) throw new Error(c);
      return r.json() as Promise<Telemetry>;
    }).catch(() => { throw new Error(c); });
    Promise.all(codes.map(get)).then(([a, b]) => {
      if (!live) return;
      setError(null);
      setLoaded({ a: prepareLap(a), b: prepareLap(b), codes });
    }).catch((e: Error) => {
      if (!live) return;
      setLoaded(null);
      setError(`Telemetry for ${e.message} isn't available for this session.`);
    });
    return () => { live = false; };
  }, [codes, dataPath]);

  useEffect(() => { sim.current.rate = rate; }, [rate]);
  useEffect(() => { sim.current.full = full; }, [full]);
  useEffect(() => { sim.current.playing = playing; }, [playing]);

  // the render loop, rebuilt whenever a new pair of laps arrives
  useEffect(() => {
    if (!loaded || !view.current || !mini.current || !traces.current || !root.current) return;
    const meta = (c: string) => drivers.find((d) => d.code === c)!;
    const [ma, mb] = loaded.codes.map(meta);
    // the timing line = the faster lap's first point; both laps start and finish exactly on it
    const fast = loaded.a.lap_time <= loaded.b.lap_time ? loaded.a : loaded.b;
    const line: [number, number] = [fast.x[0], fast.y[0]], dir: [number, number] = [fast.x[2] - fast.x[0], fast.y[2] - fast.y[0]];
    const A: Car = { lap: pinToLine(loaded.a, line, dir), code: ma.code, color: ma.color };
    const B: Car = { lap: pinToLine(loaded.b, line, dir), code: mb.code, color: mb.color === ma.color ? PAINT : mb.color };
    const ref = A.lap.lap_time <= B.lap.lap_time ? A : B;
    const tr = buildTrack(ref.lap, corners);
    const paths = trackPaths(tr);
    const lapLen = Math.min(A.lap.d[A.lap.d.length - 1], B.lap.d[B.lap.d.length - 1]);
    const winners = miniSectorWinners(A.lap, B.lap).map((w) => (w === "a" ? A.color : B.color));
    const END = Math.max(A.lap.end, B.lap.end);
    const font = getComputedStyle(root.current).fontFamily;
    const vx = view.current.getContext("2d")!, mx = mini.current.getContext("2d")!, cx = traces.current.getContext("2d", { willReadFrequently: true })!;
    const hud = (k: string) => root.current!.querySelector<HTMLElement>(`[data-hud="${k}"]`)!;
    const el = {
      clock: hud("clock"), gap: hud("gap"), ahead: hud("ahead"),
      spd: [hud("spd0"), hud("spd1")], gear: [hud("gear0"), hud("gear1")], thr: [hud("thr0"), hud("thr1")],
      brk: [hud("brk0"), hud("brk1")], thrv: [hud("thrv0"), hud("thrv1")],
    };
    let dpr = 1, traceBase: ImageData | null = null, X = (d: number) => d;
    const fit = (c: HTMLCanvasElement) => { const r = c.getBoundingClientRect(); c.width = r.width * dpr; c.height = r.height * dpr; };
    const resize = () => {
      dpr = devicePixelRatio || 1;
      fit(view.current!); fit(mini.current!); fit(traces.current!);
      X = drawTraces(cx, A, B, tr, lapLen, font, dpr);
      traceBase = cx.getImageData(0, 0, cx.canvas.width, cx.canvas.height);
    };
    const ro = new ResizeObserver(resize);
    ro.observe(view.current); ro.observe(traces.current); ro.observe(mini.current);
    resize();

    const cam = { x: 0, y: 0, h: 0, z: 0, init: false };
    const s = sim.current;
    s.T = 0;
    seekFromTrace.current = (f) => { s.T = tAtDist(ref.lap, Math.max(0, Math.min(1, f)) * lapLen); cam.init = false; };
    let last = performance.now(), hold = 0, raf = 0;

    const render = (dt: number) => {
      const T = s.T, W = vx.canvas.width, H = vx.canvas.height;
      const [ax, ay] = posAt(A.lap, T), [bx, by] = posAt(B.lap, T);
      const dA = sampleAt(A.lap, "d", T), dB = sampleAt(B.lap, "d", T);
      const g = gapAt(A.lap, B.lap, T), lead = g.lead === "a" ? A : B, back = lead === A ? B : A;
      // camera: locked to the midpoint; only heading and zoom ease
      const th = headingAt(lead.lap, Math.min(T, lead.lap.end - 0.3));
      const sep = Math.hypot(ax - bx, ay - by);
      const tz = Math.min(H / 520, Math.max(H / 2600, H / (sep * 2.4 + 380)));
      let dh = th - cam.h;
      while (dh > Math.PI) dh -= 2 * Math.PI;
      while (dh < -Math.PI) dh += 2 * Math.PI;
      cam.x = (ax + bx) / 2; cam.y = (ay + by) / 2;
      cam.h += dh * (cam.init ? 1 - Math.exp(-dt * 5) : 1);
      cam.z = cam.init ? cam.z + (tz - cam.z) * (1 - Math.exp(-dt * 0.8)) : tz;
      cam.init = true;

      vx.setTransform(1, 0, 0, 1, 0, 0);
      const bg = vx.createRadialGradient(W / 2, H * 0.55, 0, W / 2, H * 0.55, Math.max(W, H) * 0.7);
      bg.addColorStop(0, "#1d2024"); bg.addColorStop(1, "#121417");
      vx.fillStyle = bg; vx.fillRect(0, 0, W, H);
      vx.translate(W / 2, H * 0.58); vx.scale(cam.z, cam.z); vx.rotate(-cam.h - Math.PI / 2); vx.translate(-cam.x, -cam.y);
      drawTrack(vx, tr, paths, dpr);
      drawTrail(vx, back, T, s.full, dpr); drawTrail(vx, lead, T, s.full, dpr);
      const at = (c: Car): [number, number] => (c === A ? [ax, ay] : [bx, by]);
      drawCar(vx, back.color, ...at(back), headingAt(back.lap, Math.min(T, back.lap.end - 0.3)), dpr);
      drawCar(vx, lead.color, ...at(lead), th, dpr);
      drawLabels(vx, tr, vx.getTransform(), [[A, ax, ay], [B, bx, by]], font, dpr);

      drawMini(mx, tr, rotation, winners, lapLen, [[A, dA], [B, dB]], dpr);
      if (traceBase) {
        cx.putImageData(traceBase, 0, 0);
        const x = X(Math.min(Math.max(dA, dB), lapLen));
        cx.strokeStyle = "rgba(255,255,255,.55)"; cx.lineWidth = dpr;
        cx.beginPath(); cx.moveTo(x, 0); cx.lineTo(x, cx.canvas.height); cx.stroke();
      }

      el.clock.textContent = fmtLap(Math.min(T, END));
      el.gap.textContent = g.gap.toFixed(3); el.gap.style.color = lead.color;
      el.ahead.textContent = `${lead.code} ahead`; el.ahead.style.color = lead.color;
      [A, B].forEach((c, k) => {
        const thr = sampleAt(c.lap, "throttle", T), brk = stepAt(c.lap, "brake", T);
        el.spd[k].textContent = String(Math.round(sampleAt(c.lap, "speed", T)));
        el.gear[k].textContent = String(stepAt(c.lap, "gear", T) || "N");
        el.thr[k].style.width = `${thr}%`;
        el.brk[k].style.width = brk ? "100%" : "0%";
        el.thrv[k].textContent = brk ? "Brake" : `${Math.round(thr)}%`;
      });
      if (scrub.current && document.activeElement !== scrub.current) scrub.current.value = String(Math.round((T / END) * 1000));
    };

    const frame = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      if (s.seek != null) { s.T = s.seek * END; s.seek = null; cam.init = false; hold = 0; }
      if (s.playing) {
        if (s.T >= END) { hold += dt; if (hold > 1.5) { s.T = 0; hold = 0; cam.init = false; } }
        else s.T = Math.min(s.T + dt * s.rate, END);
      }
      render(dt);
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame((t) => { last = t; frame(t); });
    return () => { cancelAnimationFrame(raf); ro.disconnect(); };
  }, [loaded, drivers, corners, rotation]);

  // the one GSAP moment: five red lights, then lights out, on the first play
  const lightsTl = useRef<gsap.core.Timeline | null>(null);
  useEffect(() => () => { lightsTl.current?.kill(); }, []);
  const play = useCallback(() => {
    // nothing to play until both laps are in, and the lights sequence runs to the end once started
    if (!loaded || lightsTl.current?.isActive()) return;
    if (playing) { setPlaying(false); return; }
    if (started.current || !lights.current || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      started.current = true; setPlaying(true); return;
    }
    started.current = true;
    const bulbs = lights.current.querySelectorAll("i");
    lightsTl.current = gsap.timeline({ onComplete: () => setPlaying(true) })
      .set(lights.current, { autoAlpha: 1 })
      .to(bulbs, { backgroundColor: "#e10600", boxShadow: "0 0 18px #e10600", duration: 0.08, stagger: 0.16 })
      .to(bulbs, { backgroundColor: "#2a0c0c", boxShadow: "none", duration: 0.05 }, "+=0.35")
      .to(lights.current, { autoAlpha: 0, duration: 0.15 });
  }, [playing, loaded]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.code !== "Space" || (e.target as HTMLElement).closest("button, input, select, textarea")) return;
      e.preventDefault(); play();
    };
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, [play]);

  const onSeek = (e: MouseEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    seekFromTrace.current((e.clientX - r.left - TRACE_PAD.l) / (r.width - TRACE_PAD.l - TRACE_PAD.r));
  };

  const meta = (c: string) => drivers.find((d) => d.code === c)!;
  const ma = meta(loaded?.codes[0] ?? codes[0]), mbRaw = meta(loaded?.codes[1] ?? codes[1]);
  const mb = { ...mbRaw, color: mbRaw.color === ma.color ? PAINT : mbRaw.color };
  const hd = (m: Pickable, lap: Lap | undefined): HudDriver =>
    ({ ...m, lapTime: lap?.lap_time ?? 0, lapNumber: lap?.lap ?? 0 });
  const ha = hd(ma, loaded?.a), hb = hd(mb, loaded?.b);

  return (
    <div className="rp" ref={root}>
      <div className="pickers rp-pick">
        {([0, 1] as const).map((k) => (
          <label key={k}>{k ? "against" : "Driver"}{" "}
            <select value={codes[k]} onChange={(e) => pick(k, e.target.value)}>
              {drivers.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}
            </select>
          </label>
        ))}
      </div>
      <div className="rp-stage">
        <canvas ref={view} className="rp-view" role="img" aria-label={`Replay of ${ha.code} and ${hb.code}'s fastest laps`} />
        {error && <p className="rp-error">{error}</p>}
        <div className="rp-lights" ref={lights} aria-hidden="true">{[0, 1, 2, 3, 4].map((i) => <i key={i} />)}</div>
        {loaded && <>
          <GapPanel title={title} a={ha} b={hb} />
          <MiniMap ref={mini} a={ha} b={hb} />
          <DriverCards drivers={[ha, hb]} />
        </>}
      </div>
      <div className="rp-ctrl">
        <button type="button" className={playing ? "on" : undefined} onClick={play} disabled={!loaded}
          aria-label={playing ? "Pause" : "Play"}>{playing ? "Pause" : "Play"}</button>
        {RATES.map((r) => (
          <button key={r} type="button" className={r === rate ? "on" : undefined} aria-pressed={r === rate}
            aria-label={`Speed ${r}×`} onClick={() => setRate(r)}>{r}×</button>
        ))}
        <button type="button" aria-pressed={full} className={full ? "on" : undefined} onClick={() => setFull(!full)}>Full lines</button>
        <input ref={scrub} type="range" min={0} max={1000} defaultValue={0} aria-label="Position in the lap" disabled={!loaded}
          onInput={(e) => { sim.current.seek = Number(e.currentTarget.value) / 1000; }} />
      </div>
      {loaded && <Traces ref={traces} onSeek={onSeek} />}
    </div>
  );
}

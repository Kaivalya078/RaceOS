import CircuitOutline from "@/components/CircuitOutline";
import type { Circuit } from "@/lib/data";
import { splitEventName } from "@/lib/format";

export default function Hero({ crumb, name, story, circuit, location }: {
  crumb: React.ReactNode; name: string; story: string; circuit: Circuit; location: string;
}) {
  const [title, suffix] = splitEventName(name);
  return (
    <div className="hero">
      <div>
        <div className="crumb">{crumb}</div>
        <h1>{title}{suffix && <><br />{suffix}</>}</h1>
        <p className="lede">{story}</p>
      </div>
      <figure className="trackbox">
        <CircuitOutline circuit={circuit} />
        <figcaption>{location}, {(circuit.length / 1000).toFixed(3)} km</figcaption>
      </figure>
    </div>
  );
}

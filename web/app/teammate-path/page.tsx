import TeammatePath from "@/components/TeammatePath";
import { pageMeta } from "@/lib/data";
import { getConstructors } from "@/lib/history";

export const metadata = pageMeta("Teammate path: how two F1 drivers are linked – RaceOS",
  "The shortest chain of Formula 1 teammates linking any two drivers, from Fangio to Verstappen.");

export default function TeammatePathPage() {
  const teamNames = Object.fromEntries(getConstructors().map((c) => [c.id, c.name]));
  return (
    <main className="wrap" data-section="path">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ Teammate path</b></div>
        <h1>Teammate path</h1>
        <p className="lede">The shortest chain of teammates between any two drivers. Teammates means they started the same
          Grand Prix for the same team; each link shows the first season they shared.</p>
      </div></div>
      <section><TeammatePath teamNames={teamNames} /></section>
    </main>
  );
}

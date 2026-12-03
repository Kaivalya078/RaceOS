import CircuitCompare from "@/components/CircuitCompare";
import { pageMeta } from "@/lib/data";
import { getConstructors } from "@/lib/history";

export const metadata = pageMeta("Compare two Formula 1 circuits – RaceOS",
  "Any two Formula 1 circuits side by side: length, corners, races held, most successful drivers and teams.");

export default function CompareCircuitsPage() {
  const teamNames = Object.fromEntries(getConstructors().map((c) => [c.id, c.name]));
  return (
    <main className="wrap" data-section="ccompare">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ Compare circuits</b></div>
        <h1>Compare circuits</h1>
      </div></div>
      <section><CircuitCompare teamNames={teamNames} /></section>
    </main>
  );
}

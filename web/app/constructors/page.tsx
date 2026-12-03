import DriverFilter from "@/components/DriverFilter";
import { pageMeta } from "@/lib/data";
import { getConstructors } from "@/lib/history";

export const metadata = pageMeta("Every Formula 1 constructor since 1950 – RaceOS",
  "Every constructor that has entered a world championship race: starts, wins and titles.");

export default function ConstructorsPage() {
  const rows = getConstructors().filter((r) => r.from != null);
  return (
    <main className="wrap" data-section="constructors">
      <div className="hero hero-text"><div>
        <div className="crumb">Constructors <b>/ {rows.length}</b> / 1950 to today</div>
        <h1>Constructors</h1>
      </div></div>
      <DriverFilter rows={rows} base="constructors" noun="constructors" />
    </main>
  );
}

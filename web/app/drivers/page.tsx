import DriverFilter from "@/components/DriverFilter";
import { pageMeta } from "@/lib/data";
import { getDrivers } from "@/lib/history";

export const metadata = pageMeta("Every Formula 1 driver since 1950 – RaceOS",
  "Search every driver who has entered a world championship race: starts, wins and titles.");

export default function DriversPage() {
  const rows = [...getDrivers()].filter((r) => r.from != null);
  return (
    <main className="wrap" data-section="drivers">
      <div className="hero hero-text"><div>
        <div className="crumb">Drivers <b>/ {rows.length}</b> / 1950 to today</div>
        <h1>Drivers</h1>
      </div></div>
      <DriverFilter rows={rows} base="drivers" noun="drivers" />
    </main>
  );
}

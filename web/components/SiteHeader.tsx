import Link from "next/link";
import { getIndex } from "@/lib/data";

export default function SiteHeader() {
  const years = getIndex().seasons.map((s) => s.year).reverse();
  return (
    <header className="top">
      <div className="wrap">
        <Link className="mark" href="/">RACEOS</Link>
        <nav className="nav" aria-label="Main">
          <Link className="on" href="/">Races</Link>
        </nav>
        <nav className="season" aria-label="Season">
          {years.map((y) => <Link key={y} href={`/#season-${y}`}>{y} season</Link>)}
        </nav>
      </div>
    </header>
  );
}

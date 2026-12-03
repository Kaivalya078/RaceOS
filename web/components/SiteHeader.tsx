import Link from "next/link";
import { getSeasons } from "@/lib/history";

/** Grouped top menu; 2b sections join here as groups when they exist. */
export default function SiteHeader() {
  const latest = getSeasons().at(-1)?.year;
  return (
    <header className="top">
      <div className="wrap">
        <Link className="mark" href="/">RACEOS</Link>
        <nav className="nav" aria-label="Main">
          <Link href={`/${latest}/`}>Seasons</Link>
          <Link href="/">Races</Link>
          <Link href="/drivers/">Drivers</Link>
          <Link href="/constructors/">Constructors</Link>
          <Link href="/circuits/">Circuits</Link>
        </nav>
      </div>
    </header>
  );
}

// Copies only the flag SVGs the site uses (country codes in the history data) into public/flags.
import { copyFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";

const codes = new Set();
for (const f of ["drivers", "constructors", "circuits"])
  for (const r of JSON.parse(readFileSync(`data/history/${f}.json`, "utf-8"))) if (r.cc) codes.add(r.cc);
mkdirSync("public/flags", { recursive: true });
const missing = [];
for (const cc of codes) {
  const src = `node_modules/flag-icons/flags/4x3/${cc}.svg`;
  if (existsSync(src)) copyFileSync(src, `public/flags/${cc}.svg`);
  else missing.push(cc);
}
console.log(`copy-flags: ${codes.size - missing.length} flags`);
if (missing.length) {
  // A missing flag would render as an empty box on the site: stop the build instead.
  console.error(`copy-flags: no SVG in flag-icons for ${missing.join(" ")}`);
  process.exit(1);
}

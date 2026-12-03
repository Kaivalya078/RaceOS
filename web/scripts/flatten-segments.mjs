// ponytail: workaround for a Next.js 16.4 static-export bug on Windows. export/index.js flattens segment
// paths with replace(/\//g, "."), but on Windows the path uses "\", so prefetch files land in nested
// folders (__next.$d$year/$d$round/__PAGE__.txt) while the browser requests __next.$d$year.$d$round.__PAGE__.txt.
// Delete this script once Next fixes it (no-op on macOS/Linux builds).
import { readdirSync, renameSync, rmSync, statSync } from "node:fs";
import path from "node:path";

const flatten = (dir, prefix, into) => {
  for (const name of readdirSync(dir)) {
    const p = path.join(dir, name);
    if (statSync(p).isDirectory()) flatten(p, `${prefix}.${name}`, into);
    else renameSync(p, path.join(into, `${prefix}.${name}`));
  }
};

let moved = 0;
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const p = path.join(dir, name);
    if (!statSync(p).isDirectory()) continue;
    if (name.startsWith("__next.")) {
      flatten(p, name, dir);
      rmSync(p, { recursive: true });
      moved++;
    } else walk(p);
  }
};

walk("out");
console.log(`flatten-segments: fixed ${moved} nested prefetch folders`);

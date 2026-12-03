// Static export writes each page 5 times: index.html plus 4 RSC payload files (index.txt, __next.*) that
// next/link fetches for in-app navigation. The site uses plain <a> links (full page loads), so those files are
// never requested; deleting them keeps the deploy under Vercel Hobby's 15,000-file limit.
// Also removes the nested __next.* folders a Next 16.4 Windows export bug creates.
import { readdirSync, rmSync, statSync } from "node:fs";
import path from "node:path";

let removed = 0;
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const p = path.join(dir, name);
    if (name.startsWith("__next.") || name === "index.txt") {
      rmSync(p, { recursive: true });
      removed++;
    } else if (statSync(p).isDirectory() && p !== path.join("out", "data")) walk(p);
  }
};

walk("out");
console.log(`strip-rsc: removed ${removed} RSC payload files/folders`);

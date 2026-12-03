// Browser-side maths for Head to head and Teammate path (data from app/history/compare.py).

/** [year, round, slug, team, finishing position, qualifying position, points, pole (0|1)]: one started race. */
export type Row = [number, number, string, string, number | null, number | null, number, number];
export type Graph = { ids: string[]; teams: string[]; adj: [number, number, number][][] };
export type Shared = { year: number; round: number; slug: string; a: Row; b: Row; mates: boolean };
type Score = [number, number];

/** Who finished ahead: both classified → better position; only one classified → that one; neither → nobody. */
function ahead(a: number | null, b: number | null, needBoth: boolean): 0 | 1 | null {
  if (a == null && b == null) return null;
  if (a == null || b == null) return needBoth ? null : a == null ? 1 : 0;
  return a < b ? 0 : b < a ? 1 : null;
}

export function headToHead(a: Row[], b: Row[]) {
  const bBy = new Map(b.map((r) => [`${r[0]}-${r[1]}`, r]));
  const rows: Shared[] = a.flatMap((r) => {
    const o = bBy.get(`${r[0]}-${r[1]}`);
    return o ? [{ year: r[0], round: r[1], slug: r[2], a: r, b: o, mates: r[3] === o[3] }] : [];
  });
  const finish: Score = [0, 0], quali: Score = [0, 0];
  const mates = { races: 0, finish: [0, 0] as Score, quali: [0, 0] as Score };
  for (const s of rows) {
    const f = ahead(s.a[4], s.b[4], false), q = ahead(s.a[5], s.b[5], true);
    if (f != null) finish[f]++;
    if (q != null) quali[q]++;
    if (s.mates) {
      mates.races++;
      if (f != null) mates.finish[f]++;
      if (q != null) mates.quali[q]++;
    }
  }
  rows.sort((x, y) => y.year - x.year || y.round - x.round);
  return { shared: rows.length, finish, quali, mates, rows };
}

export function career(rows: Row[], titles: number[]) {
  return {
    starts: rows.length,
    wins: rows.filter((r) => r[4] === 1).length,
    podiums: rows.filter((r) => r[4] != null && r[4] <= 3).length,
    poles: rows.reduce((n, r) => n + r[7], 0),
    points: Math.round(rows.reduce((n, r) => n + r[6], 0) * 100) / 100,
    titles: titles.length,
  };
}

export type Link = { id: string; year: number | null; team: string | null };

/** Shortest chain of teammates from one driver to another (breadth-first search), or null if none. */
export function shortestPath(g: Graph, from: string, to: string): Link[] | null {
  const s = g.ids.indexOf(from), t = g.ids.indexOf(to);
  if (s < 0 || t < 0) return null;
  const prev = new Map<number, [number, number, number] | null>([[s, null]]);
  const queue = [s];
  for (let i = 0; i < queue.length && !prev.has(t); i++) {
    for (const [n, year, team] of g.adj[queue[i]]) {
      if (!prev.has(n)) { prev.set(n, [queue[i], year, team]); queue.push(n); }
    }
  }
  if (!prev.has(t)) return null;
  const out: Link[] = [];
  for (let n: number | undefined = t; n !== undefined;) {
    const p = prev.get(n);
    out.unshift({ id: g.ids[n], year: p ? p[1] : null, team: p ? g.teams[p[2]] : null });
    n = p ? p[0] : undefined;
  }
  return out;
}

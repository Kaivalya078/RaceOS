"use client";
import { useState, useSyncExternalStore } from "react";

const noop = () => () => {};

/** Two picked ids kept in the URL (?a=&b=) so a comparison can be shared. Unknown or identical ids fall back to
 *  the defaults. Returns null until the browser has read the URL. */
export function usePair(valid: (id: string) => boolean, defaults: [string, string]) {
  const search = useSyncExternalStore(noop, () => location.search, () => null);
  const [picked, setPicked] = useState<[string, string] | null>(null);
  let pair: [string, string] | null = picked;
  if (!pair && search != null) {
    const q = new URLSearchParams(search), a = q.get("a"), b = q.get("b");
    pair = [a && valid(a) ? a : defaults[0], b && valid(b) ? b : defaults[1]];
    if (pair[0] === pair[1]) pair = defaults;
  }
  const set = (next: [string, string]) => {
    setPicked(next);
    history.replaceState(null, "", `?a=${next[0]}&b=${next[1]}`);
  };
  return [pair, set] as const;
}

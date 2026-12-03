"use client";
import { useId, useState } from "react";

export type Person = [string, string, string | null]; // [id, name, country code]

/** Type-to-search driver picker over every driver who started a Grand Prix (native datalist). */
export default function DriverPick({ people, value, onPick, label }: {
  people: Person[]; value: string; onPick: (id: string) => void; label: string;
}) {
  const list = useId();
  const name = people.find((p) => p[0] === value)?.[1] ?? "";
  const [text, setText] = useState<string | null>(null);
  return (
    <>
      <input className="driver-pick" list={list} aria-label={label} placeholder="Type a driver's name"
        value={text ?? name} onFocus={(e) => e.target.select()}
        onChange={(e) => {
          setText(e.target.value);
          const hit = people.find((p) => p[1].toLowerCase() === e.target.value.trim().toLowerCase());
          if (hit) { onPick(hit[0]); setText(null); }
        }}
        onBlur={() => setText(null)} />
      <datalist id={list}>{people.map((p) => <option key={p[0]} value={p[1]} />)}</datalist>
    </>
  );
}

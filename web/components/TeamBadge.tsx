import { teamStyle } from "@/lib/teams";

/** Colour-and-code team mark ("MER"), not an official logo. */
export default function TeamBadge({ id, name }: { id: string | null | undefined; name?: string }) {
  const t = teamStyle(id, name);
  if (!t.code) return null;
  return <span className="badge" style={{ background: t.color, color: t.text }}>{t.code}</span>;
}

/** 3 px team-colour cell at the start of a table row. */
export function Stripe({ id }: { id: string | null | undefined }) {
  return <td className="stripe" style={{ background: teamStyle(id).color }} aria-hidden />;
}

/** Small country flag; nothing when the country has no code. */
export default function Flag({ cc, title }: { cc: string | null | undefined; title?: string }) {
  if (!cc) return null;
  // eslint-disable-next-line @next/next/no-img-element -- tiny static SVG; next/image adds nothing in a static export
  return <img className="flag" src={`/flags/${cc}.svg`} width={18} height={13} alt="" loading="lazy" title={title} />;
}

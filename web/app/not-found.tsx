
export default function NotFound() {
  return (
    <main className="wrap">
      <section>
        <h1>Off the track</h1>
        <p className="lede">There&apos;s no page here. It may be a session that hasn&apos;t run yet.</p>
        <p style={{ marginTop: 16 }}><a href="/" style={{ textDecoration: "underline" }}>Back to all races</a></p>
      </section>
    </main>
  );
}

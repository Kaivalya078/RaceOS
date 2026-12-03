// Team colours and badge codes, keyed by F1DB constructor id. Colour-and-code only: no official logos.
const T: Record<string, [string, string]> = {
  // 2026 grid
  mercedes: ["#27F4D2", "MER"], ferrari: ["#E8002D", "FER"], "red-bull": ["#3671C6", "RBR"], mclaren: ["#FF8000", "MCL"],
  "aston-martin": ["#229971", "AMR"], alpine: ["#0093CC", "ALP"], williams: ["#64C4FF", "WIL"],
  "racing-bulls": ["#6692FF", "RB"], haas: ["#B6BABD", "HAA"], audi: ["#52E252", "AUD"], cadillac: ["#C9B37E", "CAD"],
  // recent and historic
  sauber: ["#52E252", "SAU"], "kick-sauber": ["#52E252", "SAU"], alphatauri: ["#5E8FAA", "AT"], "toro-rosso": ["#469BFF", "STR"],
  "racing-point": ["#F596C8", "RP"], "force-india": ["#F596C8", "FI"], renault: ["#FFF500", "REN"], lotus: ["#FFB800", "LOT"],
  "lotus-f1": ["#B79A4F", "LOT"], "alfa-romeo": ["#C92D4B", "ALF"], "brawn": ["#D4FF00", "BGP"], "bmw-sauber": ["#6CD3FF", "BMW"],
  toyota: ["#CC1E2D", "TOY"], honda: ["#E8E8E8", "HON"], "super-aguri": ["#B71C1C", "SAF"], jaguar: ["#0C5A35", "JAG"],
  jordan: ["#F2C300", "JOR"], minardi: ["#2A2A2A", "MIN"], stewart: ["#FFFFFF", "STW"], benetton: ["#3CA14F", "BEN"],
  ligier: ["#1D5BB6", "LIG"], tyrrell: ["#1C3F94", "TYR"], brabham: ["#2D6B3C", "BRA"], march: ["#E35205", "MAR"],
  arrows: ["#F28C28", "ARR"], prost: ["#1E3C9B", "PRO"], cooper: ["#1B4F9C", "COO"],
  brm: ["#2E6B35", "BRM"], vanwall: ["#1E5631", "VAN"], maserati: ["#B5121B", "MAS"], matra: ["#1F4FA0", "MAT"],
  spyker: ["#FF6600", "SPY"], virgin: ["#C8102E", "VIR"], marussia: ["#6E0000", "MRU"],
  manor: ["#ED1C24", "MAN"], caterham: ["#005030", "CAT"], hrt: ["#B0A27A", "HRT"],
};
const GREY = "#5a5f66";

function textOn(hex: string): "#000" | "#fff" {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.4 ? "#000" : "#fff";
}

/** Stripe colour, readable badge text colour and 2–3 letter code for a constructor. */
export function teamStyle(id: string | null | undefined, name?: string): { color: string; text: string; code: string } {
  const hit = id ? T[id] : undefined;
  const color = hit?.[0] ?? GREY;
  const code = hit?.[1] ?? (name ?? id ?? "").replace(/[^A-Za-z]/g, "").slice(0, 3).toUpperCase();
  return { color, text: textOn(color), code };
}

/** Chart colour for the nth driver of a team: the team colour, the second car a lighter mix of it. */
export function seriesColour(team: string | null | undefined, nth: number): string {
  const c = teamStyle(team).color;
  return nth === 0 ? c : `color-mix(in srgb, ${c} 55%, #ffffff)`;
}

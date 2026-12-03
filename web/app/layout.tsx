import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import SiteHeader from "@/components/SiteHeader";
import "./globals.css";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], style: ["normal", "italic"], display: "swap" });

// ponytail: confirm the Vercel project name in Task 13; OG image URLs are absolute from this
export const metadata: Metadata = {
  metadataBase: new URL("https://raceos-ten.vercel.app"),
  title: "RaceOS",
  description: "Formula 1 sessions, lap times, strategy and lap replays.",
  openGraph: { title: "RaceOS", description: "Formula 1 sessions, lap times, strategy and lap replays.", siteName: "RaceOS", type: "website" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={archivo.className}>
      <body>
        <SiteHeader />
        {children}
        <footer className="wrap foot">Timing data from FastF1. <a href="https://github.com/f1db/f1db">Historical data: F1DB (CC BY 4.0).</a> Not affiliated with Formula 1.</footer>
      </body>
    </html>
  );
}

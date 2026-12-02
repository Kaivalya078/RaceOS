import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import SiteHeader from "@/components/SiteHeader";
import "./globals.css";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], style: ["normal", "italic"], display: "swap" });

export const metadata: Metadata = {
  title: "RaceOS",
  description: "Formula 1 sessions, lap times, strategy and lap replays.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={archivo.className}>
      <body>
        <SiteHeader />
        {children}
        <footer className="wrap foot">Timing data from FastF1. Not affiliated with Formula 1.</footer>
      </body>
    </html>
  );
}

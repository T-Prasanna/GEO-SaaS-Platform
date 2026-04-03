import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GEO Audit Tool — Villion",
  description: "Analyze any webpage for AI search citation readiness.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

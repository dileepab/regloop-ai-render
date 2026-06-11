import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RegLoop AI — Closed-Loop Regulatory Execution",
  description:
    "Turn regulatory change into a structured, audit-ready review package: obligations, policy mapping, gap analysis, policy pull requests, human review, and audit export.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

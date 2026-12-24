import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "Solar fault finder",
  description: "Find the days your solar panels lost power.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

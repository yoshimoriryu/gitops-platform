import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "procal — Project Cost Calculator",
  description: "procal is a project cost calculator that helps teams estimate, submit, and approve project budgets.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans">{children}</body>
    </html>
  );
}

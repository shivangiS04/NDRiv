import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "Dellivery NDR Rescue", description: "Operations console for recovering failed COD deliveries" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

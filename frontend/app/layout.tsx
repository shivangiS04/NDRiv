import "./globals.css";
import type { Metadata } from "next";
import localFont from "next/font/local";

const sans = localFont({ src: "./fonts/GeistVF.woff", variable: "--font-sans", weight: "100 900" });
const mono = localFont({ src: "./fonts/GeistMonoVF.woff", variable: "--font-mono", weight: "100 900" });

export const metadata: Metadata = { title: "Dellivery Rescue Desk", description: "Recover failed COD deliveries: AI chats, humans decide, the TMS confirms." };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${sans.variable} ${mono.variable}`}>{children}</body>
    </html>
  );
}

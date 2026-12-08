import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata = { title: "parity" };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header>
          <Link href="/"><b>parity</b></Link>
          <span className="muted">old vs new, request by request</span>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}

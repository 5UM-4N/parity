import Link from "next/link";
import type { ReactNode } from "react";
import { STATIC } from "@/lib/api";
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
        {STATIC && (
          <p className="snapshot">
            Read-only snapshot of local runs. Source and numbers:{" "}
            <a href="https://github.com/ThiruvarankanM/parity">github.com/ThiruvarankanM/parity</a>
          </p>
        )}
        <main>{children}</main>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Agent Atlas — AI Agent Repository Directory",
    template: "%s | Agent Atlas",
  },
  description: "Explore public GitHub repositories for AI agents, skills, MCP servers, frameworks, and developer tools.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <header className="site-header">
          <div className="header-inner">
            <Link className="brand" href="/" aria-label="Agent Atlas home">
              <span className="brand-mark" aria-hidden="true">A</span>
              <span>Agent Atlas</span>
            </Link>
            <nav className="main-nav" aria-label="Main navigation">
              <Link href="/repositories">Repositories</Link>
              <Link href="/#categories">Categories</Link>
              <Link className="nav-cta" href="/repositories">Explore directory <span aria-hidden="true">↗</span></Link>
            </nav>
          </div>
        </header>
        <main>{children}</main>
        <footer className="site-footer">
          Public repository metadata, linked to its GitHub source. Popularity reflects stars; it is not a quality or safety rating.
        </footer>
      </body>
    </html>
  );
}

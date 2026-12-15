import Link from "next/link";

import { EmptyState } from "@/components/EmptyState";
import { RepositoryCard } from "@/components/RepositoryCard";
import { getCategories, getRepositories } from "@/lib/api";

const descriptions: Record<string, string> = {
  "agent-skills": "Reusable instructions and skills for agent workflows.",
  "mcp-servers": "Public repositories implementing MCP servers.",
  "coding-agents": "Coding assistants and agent development tools.",
  "browser-automation": "Browser control and web automation for agents.",
  "web-scraping-search": "Crawling, extraction, and search utilities.",
  "developer-tools": "Utilities and SDKs for agent builders.",
  "agent-frameworks": "Frameworks for building and orchestrating agents.",
  "curated-collections": "Curated collections maintained in public repositories.",
  uncategorized: "Repositories that need a clearer category match.",
};

export default async function HomePage() {
  const [repoResult, categoryResult] = await Promise.allSettled([getRepositories(), getCategories()]);
  const repositories = repoResult.status === "fulfilled" ? repoResult.value : null;
  const categories = categoryResult.status === "fulfilled" ? categoryResult.value : null;

  return (
    <>
      <section className="hero">
        <div className="hero-inner">
          <p className="kicker">THE OPEN AGENT TOOLING INDEX</p>
          <h1>Find the building blocks for your next agent.</h1>
          <p className="hero-copy">
            A source-linked directory of public projects across agent frameworks, coding tools, skills, MCP servers, and automation.
          </p>
          <div className="hero-actions">
            <Link className="button button-primary" href="/repositories">Explore repositories <span aria-hidden="true"> →</span></Link>
            <Link className="button button-secondary" href="/repositories?sort=recent">Recently discovered</Link>
          </div>
        </div>
      </section>

      <section className="section" id="categories" aria-labelledby="categories-heading">
        <div className="section-heading">
          <div>
            <p className="kicker">BROWSE BY FOCUS</p>
            <h2 id="categories-heading">A map of the ecosystem</h2>
          </div>
          <p>Categories use transparent rules and source metadata.</p>
        </div>
        {categories && categories.length > 0 ? (
          <div className="category-grid">
            {categories.map((category) => (
              <Link className="category-card" href={"/repositories?category=" + encodeURIComponent(category.slug)} key={category.slug}>
                <div>
                  <h3>{category.name}</h3>
                  <p>{category.description || descriptions[category.slug] || "Explore related public repositories."}</p>
                </div>
                <span className="category-count">{category.repository_count}</span>
              </Link>
            ))}
          </div>
        ) : (
          <EmptyState
            title={categoryResult.status === "rejected" ? "Categories could not load" : "Categories are ready for discovery"}
            body={categoryResult.status === "rejected" ? "The directory API is temporarily unavailable." : "Seed the category catalog and ingest public GitHub repositories to populate this index."}
          />
        )}
      </section>

      <section className="directory-band">
        <div className="section">
          <div className="section-heading">
            <div>
              <p className="kicker">FROM THE PUBLIC INDEX</p>
              <h2>Popular repositories</h2>
            </div>
            <Link className="text-link" href="/repositories">Browse all repositories →</Link>
          </div>
          {repositories?.items.length ? (
            <>
              <div className="repo-grid">
                {repositories.items.slice(0, 4).map((repository) => (
                  <RepositoryCard key={repository.slug} repository={repository} />
                ))}
              </div>
              <div className="stat-row">
                <span><strong>{repositories.total.toLocaleString()}</strong> indexed repositories</span>
                <span>Sorted by observed GitHub stars</span>
              </div>
            </>
          ) : (
            <EmptyState
              title={repoResult.status === "rejected" ? "Repository data could not load" : "The directory is ready for its first discovery"}
              body={repoResult.status === "rejected" ? "Check that the backend and database are healthy, then try again." : "Run the documented GitHub discovery command to add source-backed public repositories."}
            />
          )}
        </div>
      </section>
    </>
  );
}

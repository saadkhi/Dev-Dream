import Link from "next/link";

import { EmptyState } from "@/components/EmptyState";
import { RepositoryCard } from "@/components/RepositoryCard";
import { getCategories, getRepositories } from "@/lib/api";

type Search = Promise<Record<string, string | string[] | undefined>>;

function one(value: string | string[] | undefined): string {
  return typeof value === "string" ? value : "";
}

export default async function RepositoriesPage({ searchParams }: { searchParams: Search }) {
  const params = await searchParams;
  const filters = {
    q: one(params.q),
    category: one(params.category),
    language: one(params.language),
    min_stars: one(params.min_stars),
    include_archived: one(params.include_archived) === "true",
    sort: (["stars", "recent", "updated"].includes(one(params.sort)) ? one(params.sort) : "stars") as "stars" | "recent" | "updated",
    page: Math.min(10000, Math.max(1, Number(one(params.page)) || 1)),
  };
  const [result, categories] = await Promise.all([
    getRepositories(filters),
    getCategories(),
  ]);

  return (
    <div className="page-shell">
      <div className="page-heading">
        <p className="kicker">PUBLIC GITHUB REPOSITORIES</p>
        <h1>Explore the directory</h1>
        <p>Search source-backed repository metadata. Stars show repository popularity; unknown fields stay unknown.</p>
      </div>

      <form className="filter-panel" action="/repositories" method="get">
        <label className="field" htmlFor="q">
          Search
          <input id="q" name="q" type="search" maxLength={200} placeholder="Name, topic, or description" defaultValue={filters.q} />
        </label>
        <label className="field" htmlFor="category">
          Category
          <select id="category" name="category" defaultValue={filters.category}>
            <option value="">All categories</option>
            {categories.map((category) => <option key={category.slug} value={category.slug}>{category.name}</option>)}
          </select>
        </label>
        <label className="field" htmlFor="language">
          Language
          <input id="language" name="language" type="text" maxLength={120} placeholder="Any language" defaultValue={filters.language} />
        </label>
        <label className="field" htmlFor="min_stars">
          Minimum stars
          <input id="min_stars" name="min_stars" type="number" min={0} max={2147483647} defaultValue={filters.min_stars} />
        </label>
        <label className="field" htmlFor="sort">
          Sort by
          <select id="sort" name="sort" defaultValue={filters.sort}>
            <option value="stars">Most stars</option>
            <option value="recent">First seen</option>
            <option value="updated">Recently pushed</option>
          </select>
        </label>
        <label className="field-check" htmlFor="include_archived">
          <input id="include_archived" name="include_archived" type="checkbox" value="true" defaultChecked={filters.include_archived} />
          Include archived
        </label>
        <button className="filter-button" type="submit">Apply filters</button>
      </form>

      <div className="result-summary" aria-live="polite">
        <span><strong>{result.total.toLocaleString()}</strong> repositories match</span>
        <span>Page {result.page}</span>
      </div>

      {result.items.length > 0 ? (
        <div className="repo-grid">
          {result.items.map((repository) => <RepositoryCard key={repository.slug} repository={repository} />)}
        </div>
      ) : (
        <EmptyState
          title="No repositories match these filters"
          body="Try a broader search or clear a filter. The directory does not fill empty results with sample data."
        />
      )}

      <nav className="pagination" aria-label="Repository result pages">
        {result.page > 1 ? <Link href={buildPageHref(filters, result.page - 1)}>← Previous</Link> : <span aria-disabled="true">← Previous</span>}
        {result.has_next ? <Link href={buildPageHref(filters, result.page + 1)}>Next →</Link> : <span aria-disabled="true">Next →</span>}
      </nav>
    </div>
  );
}

function buildPageHref(filters: {
  q: string; category: string; language: string; min_stars: string; include_archived: boolean;
  sort: "stars" | "recent" | "updated";
}, page: number): string {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.category) params.set("category", filters.category);
  if (filters.language) params.set("language", filters.language);
  if (filters.min_stars && Number(filters.min_stars) > 0) params.set("min_stars", filters.min_stars);
  if (filters.include_archived) params.set("include_archived", "true");
  if (filters.sort !== "stars") params.set("sort", filters.sort);
  if (page > 1) params.set("page", String(page));
  return "/repositories?" + params.toString();
}

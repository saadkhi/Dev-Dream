import Link from "next/link";

import type { Repository } from "@/lib/api";
import { safeGithubRepositoryUrl } from "@/lib/api";

function display(value: string | null): string {
  return value?.trim() || "Not stated";
}

export function RepositoryCard({ repository }: { repository: Repository }) {
  const safeUrl = safeGithubRepositoryUrl(repository.canonical_url);
  return (
    <article className="repo-card">
      <div className="repo-card-top">
        <span className="eyebrow">PUBLIC REPOSITORY</span>
        <span className="star-count" aria-label={repository.stars.toLocaleString() + " GitHub stars"}>
          <span aria-hidden="true">★</span> {repository.stars.toLocaleString()}
        </span>
      </div>
      <h3>
        <Link href={"/repositories/" + encodeURIComponent(repository.slug)}>{repository.name}</Link>
      </h3>
      <p className="repo-description">{repository.description || "No description provided by the repository owner."}</p>
      <div className="repo-meta">
        <span>{display(repository.language)}</span>
        <span>{display(repository.license_spdx_id)}</span>
        <span>{repository.forks.toLocaleString()} forks</span>
      </div>
      {repository.topics.length > 0 && (
        <div className="topic-list" aria-label="Repository topics">
          {repository.topics.slice(0, 5).map((topic) => (
            <span className="topic" key={topic}>{topic}</span>
          ))}
        </div>
      )}
      <div className="repo-card-bottom">
        {repository.categories.slice(0, 2).map((category) => (
          <Link className="category-pill" href={"/repositories?category=" + encodeURIComponent(category.slug)} key={category.slug}>
            {category.name}
          </Link>
        ))}
        {safeUrl ? (
          <a className="source-link" href={safeUrl} target="_blank" rel="noreferrer noopener">
            Source <span aria-hidden="true">↗</span>
          </a>
        ) : <span className="source-link muted">Source unavailable</span>}
      </div>
    </article>
  );
}

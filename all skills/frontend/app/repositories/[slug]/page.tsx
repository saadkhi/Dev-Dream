import Link from "next/link";
import { notFound } from "next/navigation";

import { getRepository, NotFoundError, safeGithubRepositoryUrl, type RepositoryDetail } from "@/lib/api";

function value(input: string | null): string {
  return input?.trim() || "Not stated";
}

function dateValue(input: string | null): string {
  if (!input) return "Not stated";
  const parsed = new Date(input);
  return Number.isNaN(parsed.valueOf())
    ? "Not stated"
    : parsed.toLocaleDateString("en", { dateStyle: "medium", timeZone: "UTC" });
}

function safeHttpsUrl(value: string): string | null {
  try {
    const parsed = new URL(value);
    if (parsed.protocol === "https:" && !parsed.username && !parsed.password) return parsed.toString();
  } catch {
    return null;
  }
  return null;
}

export default async function RepositoryDetailPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  let repository: RepositoryDetail;
  try {
    repository = await getRepository(slug);
  } catch (error) {
    if (error instanceof NotFoundError) notFound();
    throw error;
  }

  const source = safeGithubRepositoryUrl(repository.source_url);
  const homepage = repository.homepage_url ? safeHttpsUrl(repository.homepage_url) : null;
  return (
    <div className="page-shell">
      <div className="breadcrumb"><Link href="/repositories">Repositories</Link> / {repository.name}</div>
      <div className="detail-layout">
        <article className="detail-panel">
          <p className="kicker">PUBLIC GITHUB REPOSITORY</p>
          <h1>{repository.name}</h1>
          <p className="detail-description">{repository.description || "No description provided by the repository owner."}</p>
          <div className="detail-actions">
            {source && <a className="button" href={source} target="_blank" rel="noreferrer noopener">Open source repository ↗</a>}
            {homepage && <a className="button secondary" href={homepage} target="_blank" rel="noreferrer noopener">Project homepage ↗</a>}
          </div>
          <p className="notice">
            Metadata was observed from GitHub. This directory does not run or install repository code. Repository popularity does not indicate quality or safety.
          </p>
          <section className="detail-topics" aria-labelledby="topics-heading">
            <h2 id="topics-heading">GitHub topics</h2>
            {repository.topics.length ? (
              <div className="topic-list">{repository.topics.map((topic) => <span className="topic" key={topic}>{topic}</span>)}</div>
            ) : <p className="repo-description">No topics were returned by the source.</p>}
          </section>
        </article>
        <aside className="detail-sidebar" aria-label="Repository metadata">
          <h2>Repository facts</h2>
          <dl className="fact-list">
            <div><dt>GitHub stars</dt><dd>{repository.stars.toLocaleString()}</dd></div>
            <div><dt>Forks</dt><dd>{repository.forks.toLocaleString()}</dd></div>
            <div><dt>Language</dt><dd>{value(repository.language)}</dd></div>
            <div><dt>License</dt><dd>{value(repository.license_spdx_id)}</dd></div>
            <div><dt>Last pushed</dt><dd>{dateValue(repository.github_pushed_at)}</dd></div>
            <div><dt>First observed</dt><dd>{dateValue(repository.source_first_seen_at)}</dd></div>
            <div><dt>Latest star snapshot</dt><dd>{repository.snapshot_date ? repository.snapshot_stars?.toLocaleString() + " stars · " + repository.snapshot_date : "No daily snapshot yet"}</dd></div>
            <div><dt>Verification</dt><dd>{repository.verification_status.replaceAll("_", " ")}</dd></div>
            <div><dt>Static scan</dt><dd>{repository.static_scan_status.replaceAll("_", " ")}</dd></div>
          </dl>
        </aside>
      </div>
    </div>
  );
}

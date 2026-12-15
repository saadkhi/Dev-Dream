"use client";

export default function RepositoriesError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="page-shell">
      <div className="error-panel" role="alert">
        <h2>Repository search is unavailable</h2>
        <p>Check that the API is ready and try the search again.</p>
        <button className="filter-button" onClick={() => reset()}>Retry</button>
      </div>
    </div>
  );
}

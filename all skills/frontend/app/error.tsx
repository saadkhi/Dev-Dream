"use client";

export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="page-shell">
      <div className="error-panel" role="alert">
        <span className="empty-mark" aria-hidden="true">!</span>
        <h2>The directory did not load</h2>
        <p>The API may be starting or temporarily unavailable. Try again in a moment.</p>
        <button className="filter-button" onClick={() => reset()}>Try again</button>
      </div>
    </div>
  );
}

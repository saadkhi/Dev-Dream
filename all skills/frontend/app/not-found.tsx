import Link from "next/link";

export default function NotFound() {
  return (
    <div className="page-shell">
      <div className="error-panel">
        <span className="empty-mark" aria-hidden="true">404</span>
        <h2>Repository not found</h2>
        <p>This repository is not currently published in the directory.</p>
        <Link className="text-link" href="/repositories">Back to repositories</Link>
      </div>
    </div>
  );
}

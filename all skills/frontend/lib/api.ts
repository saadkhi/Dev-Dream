export type Category = {
  slug: string;
  name: string;
  description: string | null;
  repository_count: number;
};

export type Repository = {
  slug: string;
  name: string;
  description: string | null;
  canonical_url: string;
  stars: number;
  forks: number;
  language: string | null;
  license_spdx_id: string | null;
  topics: string[];
  is_archived: boolean;
  github_pushed_at: string | null;
  last_seen_at: string;
  categories: { slug: string; name: string }[];
};

export type RepositoryDetail = Repository & {
  id: string;
  homepage_url: string | null;
  github_created_at: string | null;
  github_updated_at: string | null;
  default_branch: string | null;
  head_sha: string | null;
  verification_status: string;
  static_scan_status: string;
  source_type: string;
  source_url: string;
  source_first_seen_at: string;
  snapshot_date: string | null;
  snapshot_stars: number | null;
};

export type RepositoryPage = {
  items: Repository[];
  page: number;
  page_size: number;
  total: number;
  has_next: boolean;
};

export type RepositoryFilters = {
  q?: string;
  category?: string;
  language?: string;
  min_stars?: string;
  include_archived?: boolean;
  sort?: "stars" | "recent" | "updated";
  page?: number;
};

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export class NotFoundError extends ApiError {
  constructor() {
    super("This repository is not in the directory.", 404);
    this.name = "NotFoundError";
  }
}

const apiBase = (process.env.API_INTERNAL_URL || "http://localhost:8000/api/v1").replace(/\/+$/, "");

async function requestJson<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiBase + path, {
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new ApiError("The directory API is temporarily unavailable.", 503);
  }
  if (!response.ok) {
    if (response.status === 404) throw new NotFoundError();
    throw new ApiError("The directory API could not complete this request.", response.status);
  }
  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError("The directory API returned an invalid response.", 502);
  }
}

export function repositoryQuery(filters: RepositoryFilters = {}): string {
  const params = new URLSearchParams();
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  if (filters.category) params.set("category", filters.category);
  if (filters.language) params.set("language", filters.language);
  if (filters.min_stars && Number(filters.min_stars) > 0) params.set("min_stars", filters.min_stars);
  if (filters.include_archived) params.set("include_archived", "true");
  if (filters.sort && filters.sort !== "stars") params.set("sort", filters.sort);
  if (filters.page && filters.page > 1) params.set("page", String(filters.page));
  const query = params.toString();
  return query ? "/repositories?" + query : "/repositories";
}

export function getRepositories(filters: RepositoryFilters = {}): Promise<RepositoryPage> {
  return requestJson<RepositoryPage>(repositoryQuery(filters));
}

export function getRepository(slug: string): Promise<RepositoryDetail> {
  return requestJson<RepositoryDetail>("/repositories/" + encodeURIComponent(slug));
}

export function getCategories(): Promise<Category[]> {
  return requestJson<Category[]>("/categories");
}

export function safeGithubRepositoryUrl(value: string): string | null {
  try {
    const parsed = new URL(value);
    const segments = parsed.pathname.split("/").filter(Boolean);
    if (
      parsed.protocol !== "https:" ||
      parsed.hostname !== "github.com" ||
      parsed.port !== "" ||
      parsed.username ||
      parsed.password ||
      parsed.search ||
      parsed.hash ||
      segments.length !== 2
    ) {
      return null;
    }
    return parsed.toString().replace(/\/$/, "");
  } catch {
    return null;
  }
}

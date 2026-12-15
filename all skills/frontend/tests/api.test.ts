import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  getRepository,
  getRepositories,
  NotFoundError,
  repositoryQuery,
  safeGithubRepositoryUrl,
} from "../lib/api";

describe("repository directory API", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("keeps search filters in an encoded URL", () => {
    expect(repositoryQuery({ q: "agent tools", category: "mcp-servers", sort: "recent", page: 2 })).toBe(
      "/repositories?q=agent+tools&category=mcp-servers&sort=recent&page=2",
    );
  });

  it("returns a real empty result without inventing entries", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ items: [], page: 1, page_size: 20, total: 0, has_next: false })),
    );
    await expect(getRepositories()).resolves.toMatchObject({ items: [], total: 0 });
  });

  it("surfaces missing repository pages as not found", async () => {
    vi.mocked(fetch).mockResolvedValue(new Response("{}", { status: 404 }));
    await expect(getRepository("missing")).rejects.toBeInstanceOf(NotFoundError);
  });

  it("maps API failures to a sanitized error", async () => {
    vi.mocked(fetch).mockResolvedValue(new Response("private upstream detail", { status: 503 }));
    await expect(getRepositories()).rejects.toMatchObject({
      name: "ApiError",
      message: "The directory API could not complete this request.",
    });
  });

  it("allows only canonical HTTPS GitHub repository links", () => {
    expect(safeGithubRepositoryUrl("https://github.com/openai/codex")).toBe("https://github.com/openai/codex");
    expect(safeGithubRepositoryUrl("javascript:alert(1)")).toBeNull();
    expect(safeGithubRepositoryUrl("https://github.com.evil.test/a/b")).toBeNull();
    expect(safeGithubRepositoryUrl("https://github.com:8443/a/b")).toBeNull();
    expect(safeGithubRepositoryUrl("https://github.com/a/b?token=example")).toBeNull();
  });
});

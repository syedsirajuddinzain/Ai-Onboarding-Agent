"""Tool: search_github / search_codebase (Section 15/16).

If GITHUB_TOKEN/OWNER/REPO are configured, queries the real GitHub REST
API (code search + repo metadata). Otherwise falls back to the seeded
local sample repository under data/sample-repository/, so the feature
always works without any external dependency.
"""
import os

import httpx

from app.config import get_settings

settings = get_settings()

SAMPLE_REPO_ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "data", "sample-repository")
SAMPLE_REPO_ROOT = os.path.normpath(SAMPLE_REPO_ROOT)


def github_configured() -> bool:
    return bool(settings.GITHUB_TOKEN and settings.GITHUB_OWNER and settings.GITHUB_REPO)


def _search_local_repo(query: str) -> list[dict]:
    query_terms = [t.lower() for t in query.split() if len(t) > 2]
    matches = []
    if not os.path.isdir(SAMPLE_REPO_ROOT):
        return matches

    for root, _dirs, files in os.walk(SAMPLE_REPO_ROOT):
        for fname in files:
            if not fname.endswith((".py", ".md", ".txt")):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except OSError:
                continue

            lowered = content.lower()
            score = sum(lowered.count(term) for term in query_terms)
            if score > 0:
                rel_path = os.path.relpath(fpath, SAMPLE_REPO_ROOT)
                # Grab the first matching line for a useful snippet.
                snippet_line = ""
                for line in content.splitlines():
                    if any(term in line.lower() for term in query_terms):
                        snippet_line = line.strip()
                        break
                matches.append({"file": rel_path, "score": score, "snippet": snippet_line})

    matches.sort(key=lambda m: m["score"], reverse=True)
    return matches[:5]


def search_github(query: str) -> dict:
    if github_configured():
        try:
            resp = httpx.get(
                "https://api.github.com/search/code",
                params={"q": f"{query} repo:{settings.GITHUB_OWNER}/{settings.GITHUB_REPO}"},
                headers={"Authorization": f"token {settings.GITHUB_TOKEN}"},
                timeout=15,
            )
            resp.raise_for_status()
            items = resp.json().get("items", [])
            return {
                "source": "github_api",
                "repository": f"{settings.GITHUB_OWNER}/{settings.GITHUB_REPO}",
                "results": [{"file": i["path"], "url": i["html_url"]} for i in items[:5]],
            }
        except httpx.HTTPError as exc:
            return {"source": "github_api_error", "error": str(exc), "results": []}

    return {
        "source": "local_sample_repository",
        "repository": "nexora-backend (seeded sample)",
        "results": _search_local_repo(query),
    }

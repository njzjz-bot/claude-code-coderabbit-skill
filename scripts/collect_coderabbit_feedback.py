#!/usr/bin/env python3
"""Collect CodeRabbit feedback from a GitHub pull request.

This script intentionally uses only `gh api` so it works in repositories where
GitHub CLI is already authenticated and does not require CodeRabbit credentials.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from typing import Any

CODERABBIT_MARKERS = ("coderabbit", "code rabbit")


@dataclass
class PullRequest:
    owner_repo: str
    number: int
    url: str


def run(cmd: list[str]) -> str:
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        sys.stderr.write(exc.stderr or exc.output)
        raise SystemExit(exc.returncode)


def gh_json(args: list[str]) -> Any:
    return json.loads(run(["gh", *args]))


def current_pr() -> PullRequest:
    data = gh_json(["pr", "view", "--json", "number,url,headRepositoryOwner,headRepository"])
    url = data["url"]
    parts = url.split("/")
    owner_repo = f"{parts[3]}/{parts[4]}"
    return PullRequest(owner_repo=owner_repo, number=int(data["number"]), url=url)


def parse_pr_args(argv: list[str]) -> PullRequest:
    if len(argv) == 1:
        return current_pr()
    if len(argv) == 3:
        owner_repo = argv[1]
        number = int(argv[2])
        data = gh_json(["pr", "view", str(number), "--repo", owner_repo, "--json", "url"])
        return PullRequest(owner_repo=owner_repo, number=number, url=data["url"])
    sys.stderr.write("Usage: collect_coderabbit_feedback.py [OWNER/REPO PR_NUMBER]\n")
    raise SystemExit(2)


def is_coderabbit_author(author: Any) -> bool:
    if not author:
        return False
    login = str(author.get("login", "")).lower()
    return any(marker in login for marker in CODERABBIT_MARKERS)


def md_quote(text: str, limit: int = 1200) -> str:
    text = (text or "").strip()
    if len(text) > limit:
        text = text[:limit].rstrip() + "…"
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def collect_reviews(pr: PullRequest) -> list[dict[str, Any]]:
    return gh_json(["api", f"repos/{pr.owner_repo}/pulls/{pr.number}/reviews", "--paginate"])


def collect_review_comments(pr: PullRequest) -> list[dict[str, Any]]:
    return gh_json(["api", f"repos/{pr.owner_repo}/pulls/{pr.number}/comments", "--paginate"])


def collect_issue_comments(pr: PullRequest) -> list[dict[str, Any]]:
    return gh_json(["api", f"repos/{pr.owner_repo}/issues/{pr.number}/comments", "--paginate"])


def print_section(title: str, rows: list[str]) -> None:
    if not rows:
        return
    print(f"\n## {title}\n")
    print("\n".join(rows))


def main(argv: list[str]) -> int:
    pr = parse_pr_args(argv)
    print(f"# CodeRabbit feedback for {pr.owner_repo}#{pr.number}\n")
    print(pr.url)

    reviews = [r for r in collect_reviews(pr) if is_coderabbit_author(r.get("user"))]
    review_rows = []
    for r in reviews:
        body = (r.get("body") or "").strip()
        if not body:
            continue
        review_rows.append(
            f"- Review `{r.get('id')}` ({r.get('state')}) — {r.get('html_url')}\n{md_quote(body)}"
        )
    print_section("CodeRabbit reviews", review_rows)

    comments = [c for c in collect_review_comments(pr) if is_coderabbit_author(c.get("user"))]
    comment_rows = []
    for c in comments:
        path = c.get("path", "")
        line = c.get("line") or c.get("original_line") or "?"
        comment_rows.append(
            f"- Comment `{c.get('id')}` at `{path}:{line}` — {c.get('html_url')}\n{md_quote(c.get('body') or '')}"
        )
    print_section("Inline review comments", comment_rows)

    issue_comments = [c for c in collect_issue_comments(pr) if is_coderabbit_author(c.get("user"))]
    issue_rows = []
    for c in issue_comments:
        issue_rows.append(f"- Comment `{c.get('id')}` — {c.get('html_url')}\n{md_quote(c.get('body') or '')}")
    print_section("PR timeline comments", issue_rows)

    if not (review_rows or comment_rows or issue_rows):
        print("\nNo CodeRabbit-authored PR feedback found.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

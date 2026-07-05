#!/usr/bin/env python3
"""
Create GitHub issues from markdown files in `github_issues/` using a GH token.

Usage:
  GITHUB_TOKEN=ghp_xxx python scripts/create_github_issues_from_markdown.py --owner Kore-Collective-Pty-Ltd --repo KoreNet

This script is intentionally simple and idempotent: it will skip files that appear to have been created already (by looking for an internal marker).
"""

import os
import argparse
from pathlib import Path
import requests


def find_md_files():
    p = Path("github_issues")
    if not p.exists():
        return []
    return [x for x in sorted(p.iterdir()) if x.suffix.lower() in (".md", ".markdown")]


def issue_exists(session, owner, repo, title):
    # Very small search: use list issues API and match titles (public repos only -- token must have repo scope)
    url = f"https://api.github.com/repos/{owner}/{repo}/issues"
    r = session.get(url, params={"state": "all", "per_page": 100})
    r.raise_for_status()
    for it in r.json():
        if it.get("title") == title:
            return True
    return False


def create_issue(session, owner, repo, title, body, labels=None):
    url = f"https://api.github.com/repos/{owner}/{repo}/issues"
    payload = {"title": title, "body": body}
    if labels:
        payload["labels"] = labels
    r = session.post(url, json=payload)
    r.raise_for_status()
    return r.json()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner", required=True)
    parser.add_argument("--repo", required=True)
    args = parser.parse_args()

    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print(
            "GITHUB_TOKEN environment variable not set; aborting to avoid accidental issue creation"
        )
        return

    session = requests.Session()
    session.headers.update(
        {"Authorization": f"token {token}", "Accept": "application/vnd.github+json"}
    )

    files = find_md_files()
    print(f"Found {len(files)} markdown files in github_issues/")

    for f in files:
        text = f.read_text(encoding="utf-8")
        # first line is title header '# <title>' in our generator
        first_line = text.splitlines()[0].lstrip("# ").strip()
        title = first_line
        if issue_exists(session, args.owner, args.repo, title):
            print(f"Skipping existing issue: {title}")
            continue
        print(f"Creating issue: {title}")
        created = create_issue(
            session, args.owner, args.repo, title, text, labels=["triage"]
        )
        print(f'Created issue #{created.get("number")}')


if __name__ == "__main__":
    main()

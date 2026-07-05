Maintainer Guide — Compliance Audit & Triage
===========================================

This short guide explains how to push the local branch, open a PR, and (optionally) create GitHub issues from the generated markdowns.

1) Push the branch and open a PR

powershell> git push -u origin chore/sarb-compat-triage-issues-20250926

Then open a PR via the GitHub UI or the GitHub CLI.

2) Create GitHub issues from the generated markdowns (optional)

Set the GITHUB_TOKEN environment variable (with repo scope) and run:

powershell> $env:GITHUB_TOKEN = 'ghp_xxx'
powershell> python scripts/create_github_issues_from_markdown.py --owner Kore-Collective-Pty-Ltd --repo KoreNet

3) CI: The repository contains .github/workflows/compliance-audit.yml which will run the audit on pull requests.

Notes:
- Issues are idempotent-checked by title to avoid duplicates.
- The issue-creator script uses the GitHub REST API and requires network access and token permissions.

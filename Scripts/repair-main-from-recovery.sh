#!/usr/bin/env bash
# repair-main-from-recovery.sh
#
# Safe promotion of the verified-clean KoreNet.API recovery branch into a FRESH
# full clone, then up to GitHub as a reviewable PR (no force-push, no data loss).
#
# Background (2026-06-30): `main` was left non-compiling — 294 committed .cs files
# carried unresolved git merge-conflict markers (botched merge 21ec5d5 / PR #5174
# pulling in f50e85d "Cursor: Apply local changes"). The last clean+buildable API
# lineage is commit 83d1cdc ("Route sovereign GFO endpoints through live fleet ...").
#
# The recovery branch `recovery/api-master-sovereign` =
#   83d1cdc (buildable baseline)
#   -> c8f6ee29  reapply BofA fail-gate (no fabricated EXECUTED; 503 + korenet-payment-errors)
#   -> 1e0195e9  ISO20022(6)+TreasuryExtended(6) endpoints delegate to live services
# Verified: dotnet build => 0 errors, 1711 warnings (ASP0023 route warnings; non-fatal,
#           Dockerfile builds with -p:TreatWarningsAsErrors=false).
#
# This script does NOT rewrite shared history. It pushes the recovery branch to
# origin and leaves the main-merge decision to a human PR review.
#
# Prerequisites: git, gh (GitHub CLI) authenticated, and the bundle file:
#   recovery-api-master-sovereign.bundle  (in repo root, beside this Scripts/ dir)
#
# Usage:
#   ./Scripts/repair-main-from-recovery.sh                # clone + fetch + push branch + open PR
#   WORKDIR=/tmp/korenet-fresh ./Scripts/repair-main-from-recovery.sh
set -euo pipefail
IFS=$'\n\t'

REPO_URL="${REPO_URL:-https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git}"
WORKDIR="${WORKDIR:-$PWD/korenet-fresh}"
RECOVERY_BRANCH="recovery/api-master-sovereign"
BUNDLE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/recovery-api-master-sovereign.bundle"

if [ ! -f "$BUNDLE" ]; then
  echo "ERROR: bundle not found at $BUNDLE" >&2
  echo "       Re-create it from the recovery worktree with:" >&2
  echo "       git bundle create recovery-api-master-sovereign.bundle 83d1cdc07f..$RECOVERY_BRANCH" >&2
  exit 1
fi

echo "==> 1/5  Fresh FULL clone (non-shallow) of main into $WORKDIR"
rm -rf "$WORKDIR"
git clone "$REPO_URL" "$WORKDIR"
cd "$WORKDIR"

echo "==> 2/5  Fetch recovery commits from bundle"
# 83d1cdc is reachable on origin (branch feat/live-sovereign-omega777-stub-collapse);
# fetch it first so the bundle's base ref resolves, then fetch the bundle.
git fetch origin 'refs/heads/feat/live-sovereign-omega777-stub-collapse:refs/remotes/origin/feat-live-sovereign-omega777-stub-collapse' || true
git fetch "$BUNDLE" "$RECOVERY_BRANCH:$RECOVERY_BRANCH"
git switch "$RECOVERY_BRANCH"
echo "    recovery HEAD: $(git rev-parse --short HEAD)"

echo "==> 3/5  Verify the recovery tree is conflict-free"
CONFLICTS=$(git grep -l -E '^(<<<<<<< |>>>>>>> )' -- '*.cs' 2>/dev/null | wc -l | tr -d ' ')
echo "    conflicted .cs files: $CONFLICTS  (expect 0)"
[ "$CONFLICTS" = "0" ] || { echo "ERROR: recovery tree still has conflicts" >&2; exit 1; }

echo "==> 4/5  Build verification (production Dockerfile flags)"
find . -name 'packages.lock.json' -delete
dotnet build KoreNet.API/KoreNet.API.csproj -c Release \
  -p:RestorePackagesWithLockFile=false -p:NuGetAuditMode=direct -p:TreatWarningsAsErrors=false \
  -v minimal --nologo
# restore the deleted lock files so they are not part of the pushed branch
git checkout -- . 2>/dev/null || true

echo "==> 5/5  Push branch + open PR for human review (NO force-push, NO main rewrite)"
git push -u origin "$RECOVERY_BRANCH"
if command -v gh >/dev/null 2>&1; then
  gh pr create --base main --head "$RECOVERY_BRANCH" \
    --title "Recover buildable KoreNet.API + fail-gate fabricated payment endpoints" \
    --body  "Restores a compiling API from clean baseline 83d1cdc and fail-gates the BofA / ISO20022 / TreasuryExtended fabricators. main was non-compiling (294 committed merge-conflict files via PR #5174 / f50e85d). Reviewer decides merge strategy vs main's non-API commits (docs/deploy-wiring)."
else
  echo "    gh CLI not found. Open the PR manually:"
  echo "    $REPO_URL/compare/main...$RECOVERY_BRANCH?expand=1"
fi

echo "DONE. Branch pushed and PR opened (or URL printed). Review the diff, then merge into main."

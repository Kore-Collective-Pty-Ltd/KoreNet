#!/usr/bin/env bash

set -euo pipefail
IFS=$'\n\t'

REPO_DIR="$HOME/repos/KoreNet"

cd "$REPO_DIR"
echo "=== Updating KoreNet repository in $REPO_DIR ==="

CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [ "$CURRENT_BRANCH" = "HEAD" ]; then
  echo "⚠ Detached HEAD state detected. Defaulting to 'main'."
  CURRENT_BRANCH="main"
fi
echo ">>> Detected branch: $CURRENT_BRANCH"

if ! git diff --quiet || ! git diff --cached --quiet; then
  echo ">>> Uncommitted changes detected, stashing..."
  git stash push -u -m "autostash-$(date +%Y%m%d%H%M%S)"
  STASHED=true
else
  STASHED=false
fi

echo ">>> Fetching origin..."
git fetch --all --tags

echo ">>> Checking out branch: $CURRENT_BRANCH"
git checkout "$CURRENT_BRANCH"

echo ">>> Pulling latest changes..."
git pull --rebase origin "$CURRENT_BRANCH"

echo ">>> Syncing submodules..."
git submodule sync --recursive

echo ">>> Updating submodules..."
git submodule update --init --recursive --remote --jobs 8

if [ "$STASHED" = true ]; then
  echo ">>> Restoring stashed changes..."
  git stash pop || echo "⚠ Conflicts may need manual resolution."
fi

echo "=== Update complete ==="
git status

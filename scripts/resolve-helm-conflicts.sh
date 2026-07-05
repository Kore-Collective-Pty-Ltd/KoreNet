#!/usr/bin/env bash
set -euo pipefail

ROOT="Infrastructure/helm/korenet-umbrella"

if [[ ! -d "$ROOT" ]]; then
  echo "Helm umbrella chart directory not found at $ROOT"
  exit 1
fi

pushd "$ROOT" >/dev/null

CONFLICTED="$(git status --porcelain | awk '$1=="UU"{print $2}')"

for f in $CONFLICTED; do
  if [[ "$f" =~ \.tgz$ ]]; then
    echo "Resolving binary chart artifact conflict (preferring theirs): $f"
    git checkout --theirs -- "$f" || true
    git add "$f" || true
  fi
done

if [[ -f "Chart.lock" ]]; then
  echo "Removing existing Chart.lock to regenerate dependencies"
  rm -f Chart.lock
fi

if command -v helm >/dev/null 2>&1; then
  echo "Rebuilding Helm dependencies"
  helm dependency update || helm dependency build || true
else
  echo "Helm not installed; skipping dependency rebuild."
fi

git add Chart.lock charts/* 2>/dev/null || true

popd >/dev/null

echo "Helm conflict resolution complete."

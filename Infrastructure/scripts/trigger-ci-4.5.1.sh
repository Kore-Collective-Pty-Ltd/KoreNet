#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

REPO_SLUG="${REPO_SLUG:-Kore-Collective-Pty-Ltd/KoreNet}"
WORKFLOW_BUILD="${WORKFLOW_BUILD:-build-and-push.yml}"
WORKFLOW_DEPLOY="${WORKFLOW_DEPLOY:-deploy-full-blockchain-production.yml}"
REF_BRANCH="${REF_BRANCH:-main}"
REQUIRED_TAG="${REQUIRED_TAG:-4.5.1}"

echo "Checking ACR for missing ${REQUIRED_TAG} images prior to CI trigger..."
ACR="${ACR:-korenetsacr.azurecr.io}" REQUIRED_TAG="$REQUIRED_TAG" bash "$(dirname "$0")/verify-payments-4.5.1.sh" || true

if ! command -v gh >/dev/null 2>&1; then
  echo "gh CLI not installed or not on PATH. Please trigger workflows manually:"
  echo " - ${WORKFLOW_BUILD} on ${REPO_SLUG} (ref ${REF_BRANCH})"
  echo " - ${WORKFLOW_DEPLOY} on ${REPO_SLUG} (ref ${REF_BRANCH}) if needed"
  exit 0
fi

echo "Triggering GitHub Actions workflow: ${WORKFLOW_BUILD} on ${REPO_SLUG} ref ${REF_BRANCH}"
gh workflow run "$WORKFLOW_BUILD" -R "$REPO_SLUG" -r "$REF_BRANCH" || true

echo "Optionally trigger deploy workflow after images are available:"
echo "gh workflow run ${WORKFLOW_DEPLOY} -R ${REPO_SLUG} -r ${REF_BRANCH}"

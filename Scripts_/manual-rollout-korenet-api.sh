#!/usr/bin/env bash
# Thin wrapper for local KoreNet.API go-live rollout.
#
# Full build + rollout (tag defaults to 12-char git SHA):
#   ./Scripts/manual-rollout-korenet-api.sh
#
# Rollout only (image already in ACR):
#   SKIP_BUILD=true TAG=<12-char-sha> ./Scripts/manual-rollout-korenet-api.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEPLOY="${REPO_ROOT}/Scripts/deploy/deploy-go-live-korenet-api.sh"

if [ ! -f "${DEPLOY}" ]; then
  echo "Missing ${DEPLOY}" >&2
  exit 1
fi

ARGS=()
if [ "${SKIP_BUILD:-false}" = "true" ] || [ "${SKIP_BUILD:-0}" = "1" ]; then
  ARGS+=(--skip-build)
fi
if [ -n "${TAG:-}" ]; then
  ARGS+=(--tag "${TAG}")
fi
if [ "${VERIFY:-false}" = "true" ] || [ "${VERIFY:-0}" = "1" ]; then
  ARGS+=(--verify)
fi
if [ -n "${CLUSTER:-}" ]; then
  ARGS+=(--cluster "${CLUSTER}")
fi

chmod +x "${DEPLOY}" "${REPO_ROOT}/Scripts/deploy/"*.sh
exec "${DEPLOY}" "${ARGS[@]}"

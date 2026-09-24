#!/usr/bin/env bash
# Omega Ultra sovereign stack \x97 full ecosystem orchestration runner.
# Default: parallel 50, repeat 5, sovereign stack preflight, evidence to artifacts/.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

export PATH="${PATH}:${HOME}/.local/bin}"
PARALLEL="${PARALLEL:-50}"
REPEAT="${REPEAT:-5}"
EVIDENCE_DIR="${EVIDENCE_DIR:-${REPO_ROOT}/artifacts/omega_ultra_orchestration}"
CORRELATION_ID="${CORRELATION_ID:-omega-ultra-$(date -u +%Y%m%dT%H%M%SZ)}"

EXTRA=()
if [[ "${LIVE_DEPLOY:-}" == "1" ]]; then
  EXTRA+=(--live-deploy)
fi
if [[ "${LIVE_HEALTH:-}" == "1" ]]; then
  EXTRA+=(--live-health)
fi
if [[ "${NO_SOVEREIGN_STACK:-}" == "1" ]]; then
  EXTRA+=(--no-sovereign-stack)
fi

mkdir -p "$EVIDENCE_DIR"

echo "==> Omega Ultra sovereign stack orchestration (parallel=${PARALLEL} repeat=${REPEAT})"
python3 scripts/omega_ultra_sovereign_ecosystem_orchestrator.py \
  --parallel "$PARALLEL" \
  --repeat "$REPEAT" \
  --full-sovereign-stack \
  --evidence-dir "$EVIDENCE_DIR" \
  --correlation-id "$CORRELATION_ID" \
  "${EXTRA[@]}"

echo "==> Optional: patch ingress TLS + fleet validation"
if command -v kubectl >/dev/null 2>&1; then
  if [[ -x Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh ]]; then
    bash Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh || true
  fi
  if [[ -f orchestration-tests.sh ]]; then
    bash orchestration-tests.sh || true
  fi
fi

echo "Done. Evidence: ${EVIDENCE_DIR}"

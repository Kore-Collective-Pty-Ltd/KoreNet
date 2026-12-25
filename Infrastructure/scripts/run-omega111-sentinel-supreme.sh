#!/usr/bin/env bash
# OMEGA111 Sentinel Supreme — operationally read-only, five-lane verification runner.
# Default: parallel 5, repeat 1, compile/test-backed behavioral verification,
# LICK-signed atomic evidence packs to artifacts/.
# Requires LICK_HMAC_KEY, LICK_HMAC_SECRET, or KORE_LICK_HMAC_KEY; fails closed otherwise.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

PARALLEL="${PARALLEL:-5}"
REPEAT="${REPEAT:-1}"
EVIDENCE_DIR="${EVIDENCE_DIR:-${REPO_ROOT}/artifacts/omega111_sentinel_supreme}"
CORRELATION_ID="${CORRELATION_ID:-omega111-sentinel-supreme-$(date -u +%Y%m%dT%H%M%SZ)}"

EXTRA=()
if [[ "${LIVE_PROBES:-}" == "1" || "${LIVE_HEALTH:-}" == "1" ]]; then
  EXTRA+=(--live-probes)
fi
if [[ -n "${SENTINEL_BASE_URL:-}" ]]; then
  EXTRA+=(--sentinel-base-url "$SENTINEL_BASE_URL")
fi
if [[ -n "${LEDGER_FINALITY_BASE_URL:-}" ]]; then
  EXTRA+=(--ledger-finality-base-url "$LEDGER_FINALITY_BASE_URL")
fi

if [[ -z "${LICK_HMAC_KEY:-}${LICK_HMAC_SECRET:-}${KORE_LICK_HMAC_KEY:-}" ]]; then
  echo "ERROR: LICK evidence key missing; set LICK_HMAC_KEY, LICK_HMAC_SECRET, or KORE_LICK_HMAC_KEY" >&2
  exit 2
fi

mkdir -p "$EVIDENCE_DIR"

echo "==> OMEGA111 Sentinel Supreme verification (parallel=${PARALLEL} repeat=${REPEAT}, read-only)"
python3 Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py \
  --profile omega111-sentinel-supreme \
  --parallel "$PARALLEL" \
  --repeat "$REPEAT" \
  --evidence-dir "$EVIDENCE_DIR" \
  --correlation-id "$CORRELATION_ID" \
  "${EXTRA[@]}"

echo "Done. Evidence: ${EVIDENCE_DIR}"

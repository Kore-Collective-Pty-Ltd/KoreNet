#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="${OUT_DIR:-/home/ubuntu/mt103_artifacts}"
mkdir -p "$OUT_DIR"

FABRIC_TOKEN="${FABRIC_TOKEN:-${TOKEN:-}}"
SENTINEL="${SENTINEL:-1}"
UETR="${UETR:-AUTO}"
SENTINEL_TRACE="${SENTINEL_TRACE:-}"

IDEMPOTENCY_KEY="${IDEMPOTENCY_KEY:-}"
if [ -z "${IDEMPOTENCY_KEY}" ]; then
  if command -v uuidgen >/dev/null 2>&1; then
    IDEMPOTENCY_KEY="$(uuidgen)"
  else
    IDEMPOTENCY_KEY="$(date +%s)-$RANDOM"
  fi
fi
export IDEMPOTENCY_KEY

if [ "${SENTINEL}" = "1" ] && [ -n "${FABRIC_TOKEN}" ]; then
  if [ -z "${SENTINEL_TRACE}" ]; then
    if command -v uuidgen >/dev/null 2>&1; then
      SENTINEL_TRACE="$(uuidgen)"
    else
      SENTINEL_TRACE="trace-$(date +%s)-$RANDOM"
    fi
  fi
  export SENTINEL_TRACE
  OUT_TRACE="${OUT_DIR}/sentinel_trace_$(date +%Y%m%d_%H%M%S).log"
  FABRIC_TOKEN="$FABRIC_TOKEN" UETR="$UETR" OUT="$OUT_TRACE" bash "$(dirname "$0")/sentinel_trace_monitor.sh" >/dev/null 2>&1 &
  echo "sentinel tracing started (pid $!), trace=${SENTINEL_TRACE}, out=${OUT_TRACE}"
fi

: "${TOKEN:?TOKEN (Bearer) required}"
: "${VAULT_ID:?VAULT_ID required}"
: "${AMOUNT:?AMOUNT required}"

export APPROVED_EXECUTION="${APPROVED_EXECUTION:-true}"
export DRY_RUN="${DRY_RUN:-false}"

export BEN_NAME="${BEN_NAME:-Bryan Wayne Maiden}"
export BEN_ADDR1="${BEN_ADDR1:-169 Trichardts Road}"
export BEN_ADDR2="${BEN_ADDR2:-Parkrand}"
export BEN_CITY="${BEN_CITY:-Boksburg}"
export BEN_POSTAL="${BEN_POSTAL:-1459}"
export BEN_COUNTRY="${BEN_COUNTRY:-ZA}"

export CAPITEC_ACCOUNT="${CAPITEC_ACCOUNT:-1560706447}"
export CURRENCY="${CURRENCY:-ZAR}"
export PURPOSE="${PURPOSE:-loan}"

AUDIT_TAGS="${AUDIT_TAGS:-org=KORE,env=prod,team=payments}"
export AUDIT_TAGS
export KRPT_ROUTE="${KRPT_ROUTE:-vale}"

RESP_PATH="${OUT_DIR}/capitec_mt103_response_$(date +%Y%m%d_%H%M%S).json"
API_BASE="${API_BASE:-}"

bash "$(dirname "$0")/run_capitec_mt103.sh" | tee "$RESP_PATH"

UETR_VAL=""
KOREID=""
FIELD70=""
PDF_URL=""

if command -v jq >/dev/null 2>&1; then
  UETR_VAL="$(jq -r '.uetr // .Uetr // empty' "$RESP_PATH" || true)"
  KOREID="$(jq -r '.koreId // .KoreId // empty' "$RESP_PATH" || true)"
  FIELD70="$(jq -r '.mt103.field70 // .Mt103.Field70 // .Mt103.field70 // empty' "$RESP_PATH" || true)"
  PDF_URL="$(jq -r '.pdfUrl // .PdfUrl // empty' "$RESP_PATH" || true)"
fi

if [ -n "$PDF_URL" ]; then
  PDF_OUT="${OUT_DIR}/Capitec_MT103_$(date +%Y%m%d_%H%M%S).pdf"
  set +e
  curl -fLsS -H "Authorization: Bearer ${TOKEN}" "$PDF_URL" -o "$PDF_OUT"
  rc=$?
  set -e
  if [ $rc -eq 0 ] && [ -s "$PDF_OUT" ]; then
    echo "Saved MT103 PDF: $PDF_OUT"
  else
    echo "PDF download failed or empty."
    PDF_OUT=""
  fi
fi

SUMMARY="${OUT_DIR}/summary_$(date +%Y%m%d_%H%M%S).json"
python3 - <<PY
import json, os, sys, pathlib
summary = {
  "response_path": "${RESP_PATH}",
  "uetr": "${UETR_VAL}",
  "koreId": "${KOREID}",
  "field70": "${FIELD70}",
  "pdfUrl": "${PDF_URL}",
  "pdf_path": os.environ.get("PDF_OUT",""),
  "idempotency_key": "${IDEMPOTENCY_KEY}",
  "sentinel_trace": "${SENTINEL_TRACE}"
}
pathlib.Path("${SUMMARY}").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
PY

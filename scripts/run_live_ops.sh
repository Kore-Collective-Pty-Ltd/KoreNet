#!/usr/bin/env bash
set -euo pipefail

API_BASE="${KORENET_API_BASE:-https://api.korenet.cloud}"
VERIFY="${KORENET_VERIFY_TLS:-1}"

PAIR_OUT="${PAIR_OUT:-/tmp/pairing_wf_ironhorse_live.json}"
WELLS_JSON="${WELLS_JSON:-/tmp/mt199_wells_80m_live.json}"
WELLS_RELEASE_JSON="${WELLS_RELEASE_JSON:-/tmp/release_80m_live.json}"
WELLS_PDF="${WELLS_PDF:-/tmp/FINAL_PACK_80M.pdf}"

EQUITY_JSON="${EQUITY_JSON:-/tmp/mt199_equity_10m_live.json}"
EQUITY_RELEASE_JSON="${EQUITY_RELEASE_JSON:-/tmp/release_10m_live.json}"
EQUITY_PDF="${EQUITY_PDF:-/tmp/FINAL_PACK_10M.pdf}"

SOURCE_VAULT="${SOURCE_VAULT:-kcsa_sasfin}"
WF_VAULT_ID="${WF_VAULT_ID:-wells-fargo-vault-001}"
WF_BANK_VAULT_ID="${WF_BANK_VAULT_ID:-wells-fargo-bank-001}"
WF_ACCOUNT_NAME="${WF_ACCOUNT_NAME:-Iron Horse Intl}"
WF_ACCOUNT_NUMBER="${WF_ACCOUNT_NUMBER:-7413892865}"
WF_SWIFT="${WF_SWIFT:-WFBIUS6S}"
WF_BANK_NAME="${WF_BANK_NAME:-Wells Fargo}"
WF_REFERENCE="${WF_REFERENCE:-Commercial Goofs Purchase}"

EQ_VAULT_ID="${EQ_VAULT_ID:-equity-uganda-institutional-20250905-114922}"
EQ_ACCOUNT_NAME="${EQ_ACCOUNT_NAME:-LENS ADVOCATES - FIRM ACCOUNT}"
EQ_ACCOUNT_NUMBER="${EQ_ACCOUNT_NUMBER:-1036203201906}"
EQ_SWIFT="${EQ_SWIFT:-EQBLUGKA}"
EQ_BANK_NAME="${EQ_BANK_NAME:-Equity Bank Uganda}"
EQ_REFERENCE="${EQ_REFERENCE:-Force credit – Equity drawdown}"

bash scripts/verify_api_tls.sh || true
KORENET_API_BASE="${API_BASE}" KORENET_VERIFY_TLS="${VERIFY}" scripts/check_api_access.sh || true

python3 tools/pair_wells_fargo_stp.py \
  --vault-id "${WF_VAULT_ID}" \
  --bank-vault-id "${WF_BANK_VAULT_ID}" \
  --account-name "${WF_ACCOUNT_NAME}" \
  --account-number "${WF_ACCOUNT_NUMBER}" \
  --swift "${WF_SWIFT}" \
  --source-vault "${SOURCE_VAULT}" \
  --stp --escrow --force-credit --flash-settle --institutional \
  --out-json "${PAIR_OUT}"

python3 tools/mt199_nudge_generic.py \
  --amount 80000000 \
  --currency USD \
  --swift "${WF_SWIFT}" \
  --beneficiary-name "${WF_ACCOUNT_NAME}" \
  --beneficiary-account "${WF_ACCOUNT_NUMBER}" \
  --bank-name "${WF_BANK_NAME}" \
  --reference "${WF_REFERENCE}" \
  --out-json "${WELLS_JSON}"

WELLS_KORE_ID="${WELLS_KORE_ID:-KORE-TXN-1757654314-66}"
python3 execute_release_workflow_for_transfer.py \
  --vault-id "${WF_VAULT_ID}" \
  --kore-id "${WELLS_KORE_ID}" \
  --out-json "${WELLS_RELEASE_JSON}"

python3 generate_full_comprehensive_pack.py \
  --artifacts "${WELLS_JSON}" \
  --release "${WELLS_RELEASE_JSON}" \
  --out "${WELLS_PDF}"

python3 tools/mt199_nudge_generic.py \
  --amount 10000000 \
  --currency USD \
  --swift "${EQ_SWIFT}" \
  --beneficiary-name "${EQ_ACCOUNT_NAME}" \
  --beneficiary-account "${EQ_ACCOUNT_NUMBER}" \
  --bank-name "${EQ_BANK_NAME}" \
  --reference "${EQ_REFERENCE}" \
  --vault-id "${EQ_VAULT_ID}" \
  --out-json "${EQUITY_JSON}"

EQUITY_KORE_ID="${EQUITY_KORE_ID:-}"
python3 execute_release_workflow_for_transfer.py \
  --vault-id "${EQ_VAULT_ID}" \
  --kore-id "${EQUITY_KORE_ID}" \
  --preserve-escrow \
  --out-json "${EQUITY_RELEASE_JSON}"

python3 generate_full_comprehensive_pack.py \
  --artifacts "${EQUITY_JSON}" \
  --release "${EQUITY_RELEASE_JSON}" \
  --out "${EQUITY_PDF}"

echo "OK"

#!/usr/bin/env bash
set -euo pipefail

export KORENET_API_BASE="${KORENET_API_BASE:-https://api.korenet.cloud}"
export KORENET_VERIFY_TLS="${KORENET_VERIFY_TLS:-1}"

OUT_WF="${OUT_WF:-/tmp/withdrawal_wells_80m.json}"
OUT_EQ="${OUT_EQ:-/tmp/withdrawal_equity_10m.json}"
OUT_WF_STATUS="${OUT_WF_STATUS:-/tmp/withdrawal_wells_80m_status.json}"
OUT_EQ_STATUS="${OUT_EQ_STATUS:-/tmp/withdrawal_equity_10m_status.json}"

WF_VAULT_ID="${WF_VAULT_ID:-kcsa_sasfin}"
WF_BANK_ACCOUNT_ID="${WF_BANK_ACCOUNT_ID:-wells-fargo-7413892865}"
WF_AMOUNT="${WF_AMOUNT:-80000000}"
WF_CURRENCY="${WF_CURRENCY:-USD}"
WF_REF="${WF_REF:-Commercial Goofs Purchase}"
WF_SWIFT="${WF_SWIFT:-WFBIUS6S}"
WF_BENEFICIARY="${WF_BENEFICIARY:-Iron Horse Intl}"
WF_SIGNERS="${WF_SIGNERS:-[\"bryan-maiden\",\"general-benjii\"]}"

EQ_VAULT_ID="${EQ_VAULT_ID:-equity-uganda-institutional-20250905-114922}"
EQ_BANK_ACCOUNT_ID="${EQ_BANK_ACCOUNT_ID:-equity-uganda-1036203201906}"
EQ_AMOUNT="${EQ_AMOUNT:-10000000}"
EQ_CURRENCY="${EQ_CURRENCY:-USD}"
EQ_REF="${EQ_REF:-Equity drawdown}"
EQ_SWIFT="${EQ_SWIFT:-EQBLUGKA}"
EQ_BENEFICIARY="${EQ_BENEFICIARY:-LENS ADVOCATES - FIRM ACCOUNT}"
EQ_SIGNERS="${EQ_SIGNERS:-[\"bryan-maiden\",\"general-benjii\"]}"

bash "$(dirname "$0")/verify_api_tls.sh" || true

python3 - "$OUT_WF" "$OUT_EQ" "$WF_VAULT_ID" "$WF_BANK_ACCOUNT_ID" "$WF_AMOUNT" "$WF_CURRENCY" "$WF_REF" "$WF_SWIFT" "$WF_BENEFICIARY" "$WF_SIGNERS" "$EQ_VAULT_ID" "$EQ_BANK_ACCOUNT_ID" "$EQ_AMOUNT" "$EQ_CURRENCY" "$EQ_REF" "$EQ_SWIFT" "$EQ_BENEFICIARY" "$EQ_SIGNERS" <<'PY'
import os, sys, time, json
from tools.api_client import ApiClient

out_wf, out_eq = sys.argv[1], sys.argv[2]
WF_VAULT_ID, WF_BANK_ACCOUNT_ID, WF_AMOUNT, WF_CURRENCY, WF_REF, WF_SWIFT, WF_BENEFICIARY, WF_SIGNERS = sys.argv[3:11]
EQ_VAULT_ID, EQ_BANK_ACCOUNT_ID, EQ_AMOUNT, EQ_CURRENCY, EQ_REF, EQ_SWIFT, EQ_BENEFICIARY, EQ_SIGNERS = sys.argv[11:19]

def koreid():
    return f"KORE-TXN-{int(time.time())}-{str(int(time.time()*1000))[-4:]}"

cid_wf = koreid()
cid_eq = koreid()

c = ApiClient()

wf_payload = {
    "vaultId": WF_VAULT_ID,
    "bankAccountId": WF_BANK_ACCOUNT_ID,
    "amount": float(WF_AMOUNT),
    "currency": WF_CURRENCY,
    "reference": f"{WF_REF}\nKoreID: {cid_wf}\n/ACK/REQUEST ACKNOWLEDGMENT",
    "signers": json.loads(WF_SIGNERS),
    "swiftCode": WF_SWIFT,
    "beneficiaryName": WF_BENEFICIARY
}
wf = c.post_json("/api/transfer/vault-to-bank", wf_payload)
with open(out_wf, "w") as f: json.dump({"request": wf_payload, "response": wf, "koreId": cid_wf}, f, indent=2)
print(out_wf)

eq_payload = {
    "vaultId": EQ_VAULT_ID,
    "bankAccountId": EQ_BANK_ACCOUNT_ID,
    "amount": float(EQ_AMOUNT),
    "currency": EQ_CURRENCY,
    "reference": f"{EQ_REF}\nKoreID: {cid_eq}\n/ACK/REQUEST ACKNOWLEDGMENT",
    "signers": json.loads(EQ_SIGNERS),
    "swiftCode": EQ_SWIFT,
    "beneficiaryName": EQ_BENEFICIARY
}
eq = c.post_json("/api/transfer/vault-to-bank", eq_payload)
with open(out_eq, "w") as f: json.dump({"request": eq_payload, "response": eq, "koreId": cid_eq}, f, indent=2)
print(out_eq)
PY

python3 - "$OUT_WF" "$OUT_WF_STATUS" <<'PY'
import sys, time, json, os
from tools.api_client import ApiClient
src, out = sys.argv[1], sys.argv[2]
c = ApiClient()
with open(src) as f: d = json.load(f)
tid = d.get("response",{}).get("transferId") or d.get("response",{}).get("TransferId") or d.get("response",{}).get("id") or ""
status = {}
for _ in range(60):
    if not tid:
        break
    try:
        status = c.get_json(f"/api/transfer/status/{tid}")
        if str(status.get("status","")).lower() in ("completed","failed","cancelled"):
            break
    except Exception:
        pass
    time.sleep(5)
with open(out,"w") as f: json.dump({"transferId":tid,"status":status}, f, indent=2)
print(out)
PY

python3 - "$OUT_EQ" "$OUT_EQ_STATUS" <<'PY'
import sys, time, json, os
from tools.api_client import ApiClient
src, out = sys.argv[1], sys.argv[2]
c = ApiClient()
with open(src) as f: d = json.load(f)
tid = d.get("response",{}).get("transferId") or d.get("response",{}).get("TransferId") or d.get("response",{}).get("id") or ""
status = {}
for _ in range(60):
    if not tid:
        break
    try:
        status = c.get_json(f"/api/transfer/status/{tid}")
        if str(status.get("status","")).lower() in ("completed","failed","cancelled"):
            break
    except Exception:
        pass
    time.sleep(5)
with open(out,"w") as f: json.dump({"transferId":tid,"status":status}, f, indent=2)
print(out)
PY

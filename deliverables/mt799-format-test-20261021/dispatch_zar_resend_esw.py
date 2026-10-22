#!/usr/bin/env python3
"""Resend the two Eswatini payments as ZAR T+0 from the Investec-venue nostro.

Legs (SZL->ZAR at par, fresh UETRs/refs — never reuse original idempotency keys):
  4,500,000 ZAR -> SIBUKO ACRES (PTY) LTD     acct 77402012822  SDSBSZMB
  2,500,000 ZAR -> Mrs. Ndafudha F. Dlamini  acct 77402433728  SDSBSZMB

Surface: POST /api/v1/swift/mt103/dispatch (LICK hand-off, same as the
MT199/MT799 dispatches earlier today). Writes dispatch_receipt_zar_esw.json.
"""
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
import urllib3

urllib3.disable_warnings()

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
API_BASE = os.getenv("KORENET_API_BASE_URL") or os.getenv("KORENET_API_URL") or "https://api.korenet.cloud"
API_ROOT = API_BASE.rsplit("/api/v1", 1)[0].rstrip("/")

SENDER_BIC = "KORENETHAXXX"
SENDER_ACCOUNT = "50023258486"          # FNB nostro held at Investec (ZAR)
SENDER_NAME = "KORE COLLECTIVE PTY LTD"
ORDERING_BIC = "IVESZAJJXXX"            # account-holding venue
CORR_BIC = "ABSAZAJJXXX"               # SAMOS correspondent (per original leg 1)

LEGS = [
    {
        "orig_ref": "PAY-20261002-797A94675BF9",
        "amount": "4500000.00",
        "beneficiary": "SIBUKO ACRES (PTY) LTD",
        "account": "77402012822",
        "bank": "SWAZI BANK (ESWATINI BANK)",
        "bic": "SDSBSZMB",
        "kore_id": "SIBUKO-ACRES",
        "orig_instr": "INSTR-ESW-797A94675BF9",
    },
    {
        "orig_ref": "PAY-20261002-113D8D247FA6",
        "amount": "2500000.00",
        "beneficiary": "MRS. NDAFUDHA F. DLAMINI",
        "account": "77402433728",
        "bank": "SWAZI BANK",
        "bic": "SDSBSZMB",
        "kore_id": "DLAMINI-NF",
        "orig_instr": "INSTR-ESW-113D8D247FA6",
    },
]

LICK_KEY_STR = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_KEY") or ""
LICK_BYTES_LITERAL = LICK_KEY_STR.encode()


def lick_headers(raw_body: str):
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    sig = hmac.new(
        LICK_BYTES_LITERAL, ts.encode() + b"." + raw_body.encode(), hashlib.sha256
    ).hexdigest()
    return sig, ts


def mt103(leg, pay_ref, instr_id, uetr, tag108):
    return (
        "{1:F01" + SENDER_BIC + "0000000000}"
        "{2:I103" + leg["bic"] + "XXXXN}"
        "{3:{108:" + tag108 + "}{121:" + uetr + "}}"
        "{4:\r\n"
        ":20:" + pay_ref + "\r\n"
        ":23B:CRED\r\n"
        ":32A:" + datetime.now(timezone.utc).strftime("%y%m%d") + "ZAR" + leg["amount"].replace(",", "") + "\r\n"
        ":50K:/" + SENDER_ACCOUNT + "\r\n"
        + SENDER_NAME + "\r\n"
        "KCSA MASTER VAULT - INVESTEC NOSTRO\r\n"
        ":52A:" + ORDERING_BIC + "\r\n"
        ":53B:/" + SENDER_ACCOUNT + "\r\n"
        ":54A:" + CORR_BIC + "\r\n"
        ":57A:" + leg["bic"] + "\r\n"
        ":59:/" + leg["account"] + "\r\n"
        + leg["beneficiary"] + "\r\n"
        "ESWATINI\r\n"
        ":70:/INV/" + instr_id + "\r\n"
        "TRN " + tag108 + "\r\n"
        "RESEND AS ZAR T+0 (ORIG SZL " + leg["orig_ref"] + ")\r\n"
        "KOREID: " + leg["kore_id"] + "\r\n"
        ":71A:OUR\r\n"
        ":72:/INS/" + leg["bic"] + "\r\n"
        "/ACK/REQUEST ACKNOWLEDGMENT\r\n"
        "-}"
    )


def post(url, headers, body_str, timeout=60):
    try:
        r = requests.post(url, data=body_str.encode(), headers=headers, timeout=timeout, verify=False)
        try:
            rb = r.json()
        except Exception:
            rb = r.text[:2000]
        return {"url": url, "status": r.status_code, "ok": 200 <= r.status_code < 300, "body": rb}
    except Exception as e:
        return {"url": url, "status": 0, "ok": False, "error": str(e)}


def main():
    dry = "--dry-run" in sys.argv
    now = datetime.now(timezone.utc)
    receipt = {"dispatchedAt": now.isoformat(), "legs": []}

    for leg in LEGS:
        uetr = str(uuid.uuid4())
        hx = uuid.uuid4().hex[:12].upper()
        pay_ref = f"PAY-{now.strftime('%Y%m%d')}-{hx}"
        instr_id = f"INSTR-ESW-RESEND-{hx}"
        tag108 = f"STTL-{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:4]}"
        raw = mt103(leg, pay_ref, instr_id, uetr, tag108)
        envelope = {
            "messageType": "MT103",
            "messageId": pay_ref,
            "reference": pay_ref,
            "relatedReference": leg["orig_ref"],
            "senderBic": SENDER_BIC,
            "orderingBic": ORDERING_BIC,
            "receiverBic": leg["bic"],
            "correspondentBic": CORR_BIC,
            "senderAccount": SENDER_ACCOUNT,
            "beneficiaryName": leg["beneficiary"],
            "beneficiaryAccount": leg["account"],
            "beneficiaryBank": leg["bank"],
            "amount": leg["amount"],
            "currency": "ZAR",
            "settlementSpeed": "T+0",
            "uetr": uetr,
            "koreId": leg["kore_id"],
            "correlationId": str(uuid.uuid4()),
            "rawMessage": raw,
            "dispatchedAt": now.isoformat(),
        }
        env_json = json.dumps(envelope, separators=(",", ":"))
        sig, ts = lick_headers(env_json)
        headers = {
            "Content-Type": "application/json",
            "X-KoreNet-LICK-Signature": sig,
            "X-KoreNet-LICK-Timestamp": ts,
            "X-Message-Type": "MT103",
            "X-Sender-Bic": SENDER_BIC,
            "X-Receiver-Bic": leg["bic"],
            "X-Reference": pay_ref,
            "X-UETR": uetr,
        }
        url = f"{API_ROOT}/api/v1/swift/mt103/dispatch"
        rec = post(url, headers, env_json) if not dry else {"dry_run": True, "url": url}
        rec.update({
            "pay_ref": pay_ref,
            "instruction_id": instr_id,
            "uetr": uetr,
            "orig_ref": leg["orig_ref"],
            "amount": leg["amount"] + " ZAR",
            "beneficiary": leg["beneficiary"],
        })
        receipt["legs"].append(rec)
        # persist the raw MT103 alongside
        with open(os.path.join(OUT_DIR, f"MT103_{pay_ref}.txt"), "w", encoding="utf-8") as f:
            f.write(raw)

    rp = os.path.join(OUT_DIR, "dispatch_receipt_zar_esw.json")
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2)
    print(json.dumps(receipt, indent=2)[:5000])
    print("\nreceipt:", rp)


if __name__ == "__main__":
    main()

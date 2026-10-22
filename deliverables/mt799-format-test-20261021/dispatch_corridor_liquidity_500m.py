#!/usr/bin/env python3
"""Deploy corridor liquidity: USD 500m + ZAR 500m into the IVESZAJJ corridor
nostro (FNB nostro held at Investec, account 50023258486).

Two MT202 bank-to-bank cover instructions via POST /api/v1/swift/mt202/dispatch
(LICK hand-off — same surface as today's MT103/MT199 dispatches).

  USD 500m  ordering CHASUS33XXX (TREASURY-AMERICAS-USD-001, KV-resolved)
  ZAR 500m  ordering FIRNZAJJXXX (FNB_ZAR_NOMFC_PRIMARY 62792142095)

Writes dispatch_receipt_corridor_500m.json.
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

HERE = os.path.dirname(os.path.abspath(__file__))
API_BASE = os.getenv("KORENET_API_BASE_URL") or os.getenv("KORENET_API_URL") or "https://api.korenet.cloud"
API_ROOT = API_BASE.rsplit("/api/v1", 1)[0].rstrip("/")

SENDER_BIC = "KORENETHAXXX"
CORRIDOR_BIC = "IVESZAJJXXX"
CORRIDOR_ACCOUNT = "50023258486"

LEGS = [
    {
        "amount": "500000000.00",
        "currency": "USD",
        "ordering_bic": "CHASUS33XXX",
        "ordering_label": "TREASURY-AMERICAS-USD-001",
        "ordering_account": "KV:koreconfigsa/JPM-ACCOUNT-NUMBER",
    },
    {
        "amount": "500000000.00",
        "currency": "ZAR",
        "ordering_bic": "FIRNZAJJXXX",
        "ordering_label": "FNB_ZAR_NOMFC_PRIMARY",
        "ordering_account": "62792142095",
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


def mt202(leg, pay_ref, instr_id, uetr, tag108):
    vd = datetime.now(timezone.utc).strftime("%y%m%d")
    return (
        "{1:F01" + SENDER_BIC + "0000000000}"
        "{2:I202" + CORRIDOR_BIC + "XXXXN}"
        "{3:{108:" + tag108 + "}{121:" + uetr + "}}"
        "{4:\r\n"
        ":20:" + pay_ref + "\r\n"
        ":21:" + instr_id + "\r\n"
        ":32A:" + vd + leg["currency"] + leg["amount"] + "\r\n"
        ":52A:" + leg["ordering_bic"] + "\r\n"
        ":53B:/" + leg["ordering_account"] + "\r\n"
        ":58A:/" + CORRIDOR_ACCOUNT + "\r\n"
        + CORRIDOR_BIC + "\r\n"
        ":72:/INS/" + CORRIDOR_BIC + "\r\n"
        "/ACC/CORRIDOR LIQUIDITY DEPLOYMENT\r\n"
        "/REC/IVESZAJJ_CORRIDOR POOL-IVESZAJJ\r\n"
        "/TRN/" + tag108 + "\r\n"
        "-}"
    )


def post(url, headers, body_str, timeout=60):
    try:
        r = requests.post(url, data=body_str.encode(), headers=headers,
                          timeout=timeout, verify=False)
        try:
            rb = r.json()
        except Exception:
            rb = r.text[:2000]
        return {"url": url, "status": r.status_code, "body": rb}
    except Exception as e:
        return {"url": url, "status": 0, "error": str(e)}


def main():
    dry = "--dry-run" in sys.argv
    now = datetime.now(timezone.utc)
    receipt = {"dispatchedAt": now.isoformat(), "legs": []}

    for leg in LEGS:
        uetr = str(uuid.uuid4())
        hx = uuid.uuid4().hex[:12].upper()
        pay_ref = f"LIQ-{leg['currency']}-{now.strftime('%Y%m%d')}-{hx}"
        instr_id = f"LIQDPL-IVESZAJJ-{hx}"
        tag108 = f"LIQ-{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:4]}"
        raw = mt202(leg, pay_ref, instr_id, uetr, tag108)
        envelope = {
            "messageType": "MT202",
            "messageId": pay_ref,
            "reference": pay_ref,
            "relatedReference": instr_id,
            "senderBic": SENDER_BIC,
            "orderingBic": leg["ordering_bic"],
            "receiverBic": CORRIDOR_BIC,
            "senderAccount": leg["ordering_account"],
            "beneficiaryName": "IVESZAJJ_CORRIDOR — FNB nostro at Investec",
            "beneficiaryAccount": CORRIDOR_ACCOUNT,
            "beneficiaryBank": "Investec Bank Limited (corridor nostro)",
            "amount": leg["amount"],
            "currency": leg["currency"],
            "settlementSpeed": "T+0",
            "uetr": uetr,
            "koreId": "IVESZAJJ-CORRIDOR",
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
            "X-Message-Type": "MT202",
            "X-Sender-Bic": SENDER_BIC,
            "X-Receiver-Bic": CORRIDOR_BIC,
            "X-Reference": pay_ref,
            "X-UETR": uetr,
        }
        url = f"{API_ROOT}/api/v1/swift/mt202/dispatch"
        result = post(url, headers, env_json) if not dry else {"dry_run": True, "url": url}
        result.update({
            "pay_ref": pay_ref,
            "instruction_id": instr_id,
            "uetr": uetr,
            "trn": tag108,
            "amount": f"{leg['amount']} {leg['currency']}",
            "ordering": leg["ordering_label"],
        })
        receipt["legs"].append(result)
        with open(os.path.join(HERE, f"MT202_{pay_ref}.txt"), "w", encoding="utf-8") as f:
            f.write(raw)

    rp = os.path.join(HERE, "dispatch_receipt_corridor_500m.json")
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()

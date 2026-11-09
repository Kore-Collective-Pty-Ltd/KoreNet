#!/usr/bin/env python3
"""Dispatch USD 477,777,777.77 MT103 to Khadija Islam Perfume Trading L.L.C
at Emirates Islamic Bank (MEBLAEADXXX) — funded from the FNB nostro held at
Investec (acct 50023258486), routed out via FNB (FIRNZAJJXXX). T+0 value date.

Surface: POST /api/v1/swift/mt103/dispatch (LICK hand-off — same as today's
earlier dispatches). Fresh UETR: the runbook-pinned UETR belongs to the JPM
spec and is NOT reused. Writes dispatch_receipt_477m_eib.json.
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
NOSTRO_ACCOUNT = "50023258486"          # FNB nostro held at Investec
ORDERING_BIC = "IVESZAJJXXX"            # account-servicing FI
COVER_BIC = "FIRNZAJJXXX"               # out via FNB
RECEIVER_BIC = "MEBLAEADXXX"            # Emirates Islamic Bank
BEN_IBAN = "AE100340003708501517102"
BEN_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BEN_BANK = "Emirates Islamic Bank PJSC, Dubai"
AMOUNT = "477777777.77"
CCY = "USD"
RELATED = "GLOBALPI-OUT-20261007-006"   # original registered instruction ref
KORE_ID = "BEN-MEBL-3708501517102"

LICK_KEY_STR = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_KEY") or ""
LICK_BYTES_LITERAL = LICK_KEY_STR.encode()


def lick_headers(raw_body: str):
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    sig = hmac.new(
        LICK_BYTES_LITERAL, ts.encode() + b"." + raw_body.encode(), hashlib.sha256
    ).hexdigest()
    return sig, ts


def mt103(pay_ref, instr_id, uetr, tag108):
    vd = datetime.now(timezone.utc).strftime("%y%m%d")
    return (
        "{1:F01" + SENDER_BIC + "0000000000}"
        "{2:I103" + RECEIVER_BIC + "XXXXN}"
        "{3:{108:" + tag108 + "}{121:" + uetr + "}}"
        "{4:\r\n"
        ":20:" + pay_ref + "\r\n"
        ":23B:CRED\r\n"
        ":32A:" + vd + CCY + AMOUNT + "\r\n"
        ":50K:/" + NOSTRO_ACCOUNT + "\r\n"
        "KORE COLLECTIVE PTY LTD\r\n"
        "KCSA MASTER VAULT - FNB NOSTRO AT INVESTEC\r\n"
        ":52A:" + ORDERING_BIC + "\r\n"
        ":53B:/" + NOSTRO_ACCOUNT + "\r\n"
        ":54A:" + COVER_BIC + "\r\n"
        ":57A:" + RECEIVER_BIC + "\r\n"
        ":59:/" + BEN_IBAN + "\r\n"
        + BEN_NAME + "\r\n"
        "UNITED ARAB EMIRATES\r\n"
        ":70:/INV/" + instr_id + "\r\n"
        "TRN " + tag108 + "\r\n"
        "RELATED " + RELATED + "\r\n"
        "KOREID: " + KORE_ID + "\r\n"
        ":71A:OUR\r\n"
        ":72:/INS/" + RECEIVER_BIC + "\r\n"
        "/ACK/REQUEST ACKNOWLEDGMENT\r\n"
        "-}"
    )


def main():
    dry = "--dry-run" in sys.argv
    now = datetime.now(timezone.utc)
    uetr = str(uuid.uuid4())
    hx = uuid.uuid4().hex[:12].upper()
    pay_ref = f"PAY-{now.strftime('%Y%m%d')}-{hx}"
    instr_id = f"INSTR-EIB-{hx}"
    tag108 = f"STTL-{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:4]}"
    raw = mt103(pay_ref, instr_id, uetr, tag108)

    envelope = {
        "messageType": "MT103",
        "messageId": pay_ref,
        "reference": pay_ref,
        "relatedReference": RELATED,
        "senderBic": SENDER_BIC,
        "orderingBic": ORDERING_BIC,
        "receiverBic": RECEIVER_BIC,
        "correspondentBic": COVER_BIC,
        "senderAccount": NOSTRO_ACCOUNT,
        "beneficiaryName": BEN_NAME,
        "beneficiaryAccount": BEN_IBAN,
        "beneficiaryBank": BEN_BANK,
        "amount": AMOUNT,
        "currency": CCY,
        "settlementSpeed": "T+0",
        "uetr": uetr,
        "koreId": KORE_ID,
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
        "X-Receiver-Bic": RECEIVER_BIC,
        "X-Reference": pay_ref,
        "X-UETR": uetr,
    }
    url = f"{API_ROOT}/api/v1/swift/mt103/dispatch"
    if dry:
        result = {"dry_run": True, "url": url}
    else:
        r = requests.post(url, data=env_json.encode(), headers=headers,
                          timeout=60, verify=False)
        try:
            rb = r.json()
        except Exception:
            rb = r.text[:2000]
        result = {"url": url, "status": r.status_code, "body": rb}

    receipt = {
        "dispatchedAt": now.isoformat(),
        "pay_ref": pay_ref,
        "instruction_id": instr_id,
        "uetr": uetr,
        "trn": tag108,
        "related_reference": RELATED,
        "amount": f"{AMOUNT} {CCY}",
        "funding": "FNB nostro at Investec 50023258486 -> FIRNZAJJXXX -> MEBLAEADXXX",
        "beneficiary": BEN_NAME,
        "result": result,
    }
    with open(os.path.join(HERE, f"MT103_{pay_ref}.txt"), "w", encoding="utf-8") as f:
        f.write(raw)
    rp = os.path.join(HERE, "dispatch_receipt_477m_eib.json")
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()

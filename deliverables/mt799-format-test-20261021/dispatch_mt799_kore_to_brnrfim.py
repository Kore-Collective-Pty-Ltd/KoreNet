#!/usr/bin/env python3
"""Dispatch the MT799 pre-advice (ref BA48693709024368) to BRNRFIM.

Sender: KORENETHAXXX (KoreNet) — body byte-identical to the source MT799.
Two surfaces, same method as the estate's MT199 dispatches:
  1. POST /api/v1/swift/mt199          — JWT + x-lick-sig (canonical\n+ts)
  2. POST /api/v1/swift/mt199/dispatch — X-KoreNet-LICK-* over "{ts}.{rawBody}"

Writes dispatch_receipt.json next to this script.
"""
import base64
import binascii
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
RECEIVER_BIC = "BRNRFIM1XXX"
REF20 = "BA48693709024368"

NARRATIVE_LINES = [
    "WE, BARCLAYS BANK PLC LOCATED AT LEICESTER LE87 2BB, UNITED KINGDOM, AT THIS MOMENT CONFIRM WITH FULL BANK",
    "RESPONSIBILITY, UNDER THE REQUEST OF AND ON BEHALF OF ALLIANCE GLOBAL BANCO LTD , THAT WE ARE READY, WILLING AND ABLE TO",
    "ISSUE AN UNCONDITIONAL, IRREVOCABLE, TRANSFERABLE, AND ASSIGNABLE, CALLABLE, CASH BACKED STANDBY LETTER OF CREDIT",
    "(SBLC) OF ICC 600 FORMAT, IN FAVOUR OF PT. JALINAN SAHABAT NUSANTARA IN THE TOTAL AMOUNT OF EURO TWO HUNDRED AND FIFTY",
    "MILLION (EURO 250,000,000.00) IN THE LAWFUL CURRENCY OF THE EUROPEAN UNION WITH MATURITY DATE OF ONE YEAR AND ONE DAY",
    "FROM ISSUANCE DATE. IT SHALL BE TRANSMITTED VIA SWIFT MT-760 WITHIN 48 BANK HOURS UPON RECEIVING THE ELECTRONIC ANSWER",
    "ON MT-799 CONFIRMATION OF READINESS ON BEHALF OF YOUR CLIENT. PLEASE CONFIRM YOU ARE READY WILLING AND ABLE TO RECEIVE",
    "VIA SWIFT OUR MT-760 INTO YOUR CLIENT'S ABOVE- LISTED ACCOUNT AND FUND OUR CASH-BACKED, ASSIGNABLE, TRANSFERABLE,",
    "UNCONDITIONAL AND CALLABLE STANDBY LETTER OF CREDIT IN FULL ACCORDANCE WITH THE AGREEMENT BEARING TRANSACTION CODE",
    "BA48693709024368. THIS SWIFT MESSAGE IS VERIFIABLE ON A NORMAL BANK-TO-BANK BASIS WITH FULL BANKING RESPONSIBILITY UPON",
    "RECEIPT OF CLEARANCE FROM OUR CLIENT. THERE WILL BE NO LIENS AND ENCUMBRANCES ON THIS INSTRUMENT, WHICH SHALL BE",
    "DELIVERED AND AVAILED VIA MT760 AND EXACT STANDBY LETTER OF CREDIT (SBLC).",
    "THIS PRE-ADVICE IS VALID FOR FOUR (4) INTERNATIONAL BANKING DAYS ONLY AS AN OPERATIVE INSTRUMENT; NO MAIL CONFIRMATION",
    "WILL FOLLOW. ALL CHARGES ARE FOR THE ACCOUNT OF APPLICANT.",
    "FOR AND BEHALF OF BARCLAYS BANK PLC, LEICESTER LE87 2BB, UNITED KINGDOM.",
    "AUTHORIZED OFFICER",
    "MR. CS VENKATAKRISHNAN, GROUP CHIEF EXECUTIVE",
    "MS. ANNA CROSS, GROUP FINANCE DIRECTOR",
]

UETR = str(uuid.uuid4())
KORE_ID = f"SWIFTNET-MT799-{REF20}"
CORR_ID = str(uuid.uuid4())

# --------------------------------------------------------------------------
# Keys / auth helpers (parity with Scripts/execute_investec_account_closures_*)
# --------------------------------------------------------------------------
JWT_SECRET = os.getenv("KORENET_JWT_SECRET") or os.getenv("JWT_SECRET") or os.getenv("JWT_BEARER")
LICK_KEY_STR = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_KEY") or JWT_SECRET or ""


def _hmac_bytes(key_str: str) -> bytes:
    """LickKeyService parity: base64 first, UTF-8 fallback."""
    try:
        raw = base64.b64decode(key_str, validate=True)
        if len(raw) >= 16 and len(key_str) % 4 == 0:
            return raw
    except (binascii.Error, ValueError):
        pass
    return key_str.encode()


LICK_BYTES = _hmac_bytes(LICK_KEY_STR)
LICK_BYTES_LITERAL = LICK_KEY_STR.encode()  # BounceBackController uses raw UTF-8


def _jwt() -> str:
    import jwt as _jwt_mod

    key_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "superadmin",
        "email": "bryan@korenet.cloud",
        "role": ["superadmin", "transfers.write", "transfers.read"],
        "roles": "swift:send,swift:receive,transfers.write,lick:all,uv:all",
        "permissions": ["swift:send", "swift:receive"],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "exp": now.timestamp() + 86400,
    }
    return _jwt_mod.encode(payload, key_bytes, algorithm="HS256")


def lick_sig_body_ts(body_json: str):
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    try:
        canonical = json.dumps(json.loads(body_json), separators=(",", ":"))
    except Exception:
        canonical = body_json.strip()
    sig = hmac.new(LICK_BYTES, (canonical + "\n" + ts).encode(), hashlib.sha256).hexdigest()
    return sig, ts


def lick_headers_rawbody(raw_body: str):
    """BounceBackController canonical form: HMACSHA256 over '{ts}.{rawBody}'."""
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    msg = ts.encode() + b"." + raw_body.encode()
    sig = hmac.new(LICK_BYTES_LITERAL, msg, hashlib.sha256).hexdigest()
    return sig, ts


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


# --------------------------------------------------------------------------
# FIN blocks
# --------------------------------------------------------------------------
def fin_block(msg_type: str) -> str:
    body = "\r\n".join([":20:" + REF20] + [":79:" + NARRATIVE_LINES[0]] + NARRATIVE_LINES[1:])
    return (
        "{1:F01" + SENDER_BIC + "0000000000}"
        "{2:I" + msg_type + RECEIVER_BIC + "N1}"
        "{4:\r\n" + body + "\r\n-}"
    )


def main():
    dry = "--dry-run" in sys.argv
    receipt = {"ref": REF20, "senderBic": SENDER_BIC, "receiverBic": RECEIVER_BIC,
               "uetr": UETR, "koreId": KORE_ID, "correlationId": CORR_ID,
               "dispatchedAt": datetime.now(timezone.utc).isoformat(), "sends": {}}

    # -- way 1: POST /api/v1/swift/mt199 (MT199Request) ----------------------
    mt199_body = {
        "messageId": REF20,
        "relatedReference": REF20,
        "narrative": NARRATIVE_LINES,
        "senderBic": SENDER_BIC,
        "receiverBic": RECEIVER_BIC,
        "authorizedOfficers": {
            "settlementIdentity": "bryan@korenet.cloud",
            "beneficialOwner": "Bryan Wayne Maiden",
            "ops": "acbops@korenet.cloud",
        },
        "digitalStamp": UETR,
    }
    body_json = json.dumps(mt199_body, separators=(",", ":"))
    sig, ts = lick_sig_body_ts(body_json)
    idem = str(uuid.uuid4())
    h1 = {
        "Authorization": f"Bearer {_jwt()}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": idem,
        "idempotency-key": idem,
        "X-KoreID": KORE_ID,
        "X-Correlation-Id": CORR_ID,
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-lick-variant": "omega-celestial-sovereign-quantum",
        "x-sentinel-trace": str(uuid.uuid4()),
        "X-KoreNet-Client": "mt799-preadvice-dispatch/1.0",
    }
    u1 = f"{API_ROOT}/api/v1/swift/mt199"
    receipt["sends"]["mt199_endpoint"] = (
        {"dry_run": True, "url": u1, "payload": mt199_body} if dry else post(u1, h1, body_json)
    )

    # -- way 2: POST /api/v1/swift/mt199/dispatch (hand-off envelope) --------
    envelope = {
        "messageType": "MT799",
        "messageId": REF20,
        "relatedReference": REF20,
        "senderBic": SENDER_BIC,
        "receiverBic": RECEIVER_BIC,
        "narrative": "\r\n".join(NARRATIVE_LINES),
        "uetr": UETR,
        "koreId": KORE_ID,
        "correlationId": CORR_ID,
        "nonValueBearing": True,
        "rawMessage": fin_block("799"),
        "dispatchedAt": datetime.now(timezone.utc).isoformat(),
    }
    env_json = json.dumps(envelope, separators=(",", ":"))
    sig2, ts2 = lick_headers_rawbody(env_json)
    h2 = {
        "Content-Type": "application/json",
        "X-KoreNet-LICK-Signature": sig2,
        "X-KoreNet-LICK-Timestamp": ts2,
        "X-Message-Type": "MT799",
        "X-Sender-Bic": SENDER_BIC,
        "X-Receiver-Bic": RECEIVER_BIC,
        "X-Reference": REF20,
        "X-UETR": UETR,
        "X-Kore-Id": KORE_ID,
        "X-Non-Value-Bearing": "true",
    }
    u2 = f"{API_ROOT}/api/v1/swift/mt199/dispatch"
    receipt["sends"]["dispatch_handoff"] = (
        {"dry_run": True, "url": u2, "envelope": envelope} if dry else post(u2, h2, env_json)
    )

    rp = os.path.join(OUT_DIR, "dispatch_receipt.json")
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2)
    print(json.dumps(receipt, indent=2)[:4000])
    print("\nreceipt:", rp)


if __name__ == "__main__":
    main()

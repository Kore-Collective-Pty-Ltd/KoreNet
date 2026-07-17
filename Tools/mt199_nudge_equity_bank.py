#!/usr/bin/env python3
import argparse
import json
import os
import uuid
from datetime import datetime, timezone

import requests

API_BASE = os.environ["KORENET_API_URL"]
TOKEN = os.environ.get("KORE_API_KEY") or os.environ["KORENET_PROD_TOKEN"]


def headers():
    return {
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
    }


def ts():
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def build_mt199(
    amount,
    currency,
    bank_name,
    swift,
    beneficiary_name,
    beneficiary_account,
    reference,
    kore_id,
):
    transaction_ref = f"EQUITY-UGANDA-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    uetr = str(uuid.uuid4())
    amount_str = f"{int(amount):,}".replace(",", "") + ",00"
    date_ymd = datetime.now().strftime("%y%m%d")
    field70 = reference or "Force credit notification"
    if kore_id:
        field70 = f"{field70}\n{kore_id}"
    msg = {
        "messageType": "MT199",
        "messageHeader": {
            "applicationHeader": {
                "messageType": "199",
                "destinationAddress": (
                    swift + "XXX"
                    if not swift.endswith("XXX") and len(swift) == 8
                    else swift
                ),
                "priority": "U",
                "deliveryMonitoring": "3",
                "obsolescencePeriod": "020",
            },
            "userHeader": {
                "serviceIdentifier": "01",
                "bankingPriority": "U",
                "messageUserReference": f"MUR{datetime.now().strftime('%y%m%d%H%M%S')}",
                "validationFlag": "STP",
            },
        },
        "messageText": {
            "field20": transaction_ref,
            "field21": "NONREF",
            "field25": f"/USD{amount_str}",
            "field32A": f"{date_ymd}{currency}{amount_str}",
            "field50K": "KoreNet Operations\nKore Collective Pty Ltd\nSouth Africa",
            "field57A": swift,
            "field59": f"/{beneficiary_account}\n{beneficiary_name}\n{bank_name}\nUganda",
            "field70": field70,
            "field71A": "OUR",
            "field72": "/ACK/REQUEST ACKNOWLEDGMENT",
        },
        "messageTrailer": {
            "checksumTrailer": {"checksum": "000000"},
            "systemTrailer": {
                "delayedMessage": "N",
                "messageReference": f"{datetime.now().strftime('%y%m%d%H%M')}{uuid.uuid4().hex[:6].upper()}",
                "timestamp": datetime.now(timezone.utc).strftime("%y%m%d%H%M"),
            },
        },
        "nudgeInstructions": {
            "nudgeType": "FORCE_CREDIT_NOTIFICATION",
            "priority": "URGENT",
            "forceExecution": True,
            "accountNudge": True,
            "settlementInstruction": "T+0_IMMEDIATE",
        },
        "meta": {
            "uetr": uetr,
            "transaction_ref": transaction_ref,
            "amount": amount,
            "currency": currency,
            "bank": bank_name,
            "swift": swift,
            "beneficiary_name": beneficiary_name,
            "beneficiary_account": beneficiary_account,
        },
    }
    return msg


def post_with_validation(path, payload):
    url = f"{API_BASE}{path}"
    h = headers()
    h["X-Idempotency-Key"] = str(uuid.uuid4())
    r = requests.post(url, headers=h, json=payload, timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"POST {path} failed: {r.status_code} {r.text[:500]}")
    return r.json(), r.status_code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--amount", type=float, default=10000000.0)
    ap.add_argument("--currency", default="USD")
    ap.add_argument("--bank-name", default="EQUITY BANK UGANDA")
    ap.add_argument("--swift", default="EQBLUGKA")
    ap.add_argument("--beneficiary-name", default="LENS ADVOCATES - FIRM ACCOUNT")
    ap.add_argument("--beneficiary-account", default="1036203201906")
    ap.add_argument("--reference", default="Force credit with MT199 nudge")
    ap.add_argument("--kore-id", default="")
    ap.add_argument("--out-json", default=f"/tmp/mt199_equity_{ts()}.json")
    args = ap.parse_args()

    msg = build_mt199(
        args.amount,
        args.currency,
        args.bank_name,
        args.swift,
        args.beneficiary_name,
        args.beneficiary_account,
        args.reference,
        args.kore_id,
    )

    payload = {"mt199Message": msg, "meta": msg["meta"]}

    data, code = post_with_validation("/api/swift/mt199-nudge", payload)
    final = {
        "mode": "online",
        "request": payload,
        "responses": [
            {
                "endpoint": "/api/swift/mt199-nudge",
                "code": code,
                "data": data,
            }
        ],
    }

    with open(args.out_json, "w") as f:
        json.dump(final, f, indent=2)
    print(args.out_json)


if __name__ == "__main__":
    main()

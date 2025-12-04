#!/usr/bin/env python3
import os
import json
import argparse
import uuid
from datetime import datetime, timezone
import requests
from requests.exceptions import RequestException

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud")
TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
VERIFY_TLS_DEFAULT = str(os.getenv("KORENET_VERIFY_TLS", "1")).lower() not in (
    "0",
    "false",
    "no",
)


def headers():
    if TOKEN:
        return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
    return {"Content-Type": "application/json"}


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
    country,
    ordering_name,
    ordering_addr1,
    ordering_addr2,
):
    transaction_ref = f"{bank_name.replace(' ','-').upper()}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    uetr = str(uuid.uuid4()).upper()
    amount_int = int(round(float(amount)))
    amount_str = f"{amount_int:,}".replace(",", "") + ",00"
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
                    if len(swift) == 8 and not swift.endswith("XXX")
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
            "field25": f"/{currency}{amount_str}",
            "field32A": f"{date_ymd}{currency}{amount_str}",
            "field50K": f"{ordering_name}\n{ordering_addr1}\n{ordering_addr2}",
            "field57A": swift,
            "field59": f"/{beneficiary_account}\n{beneficiary_name}\n{bank_name}\n{country}",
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
            "country": country,
        },
    }
    return msg


def try_post(path, payload, verify_tls=True):
    try:
        r = requests.post(
            f"{API_BASE}{path}",
            headers=headers(),
            json=payload,
            timeout=60,
            verify=verify_tls,
        )
        if r.status_code == 404:
            return None, 404, "not_found"
        r.raise_for_status()
        if "application/json" in r.headers.get("content-type", "").lower():
            return r.json(), r.status_code, "ok"
        return {"text": r.text}, r.status_code, "ok"
    except RequestException as e:
        return {"error": str(e)}, 0, "error"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--amount", type=float, required=True)
    ap.add_argument("--currency", default="USD")
    ap.add_argument("--bank-name", required=True)
    ap.add_argument("--swift", required=True)
    ap.add_argument("--beneficiary-name", required=True)
    ap.add_argument("--beneficiary-account", required=True)
    ap.add_argument("--country", default="US")
    ap.add_argument("--reference", default="Force credit with MT199 nudge")
    ap.add_argument("--kore-id", default="")
    ap.add_argument("--ordering-name", default="KoreNet Operations")
    ap.add_argument("--ordering-addr1", default="Kore Collective Pty Ltd")
    ap.add_argument("--ordering-addr2", default="South Africa")
    ap.add_argument("--out-json", default=f"/tmp/mt199_generic_{ts()}.json")
    ap.add_argument("--insecure-skip-verify", action="store_true")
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
        args.country,
        args.ordering_name,
        args.ordering_addr1,
        args.ordering_addr2,
    )

    payload = {"mt199Message": msg, "meta": msg.get("meta", {})}
    responses = []
    verify = VERIFY_TLS_DEFAULT and (not args.insecure_skip_verify)
    data, code, status = try_post("/api/swift/mt199-nudge", payload, verify_tls=verify)
    responses.append(
        {
            "endpoint": "/api/swift/mt199-nudge",
            "code": code,
            "status": status,
            "data": data,
        }
    )
    mode = "online" if status == "ok" else "offline"
    if status != "ok":
        data2, code2, status2 = try_post(
            "/api/KoreVaultMaster/swift/mt199", payload, verify_tls=verify
        )
        responses.append(
            {
                "endpoint": "/api/KoreVaultMaster/swift/mt199",
                "code": code2,
                "status": status2,
                "data": data2,
            }
        )
        if status2 == "ok":
            mode = "online"
    final = {"mode": mode, "request": payload, "responses": responses}
    with open(args.out_json, "w") as f:
        json.dump(final, f, indent=2)
    print(args.out_json)


if __name__ == "__main__":
    main()

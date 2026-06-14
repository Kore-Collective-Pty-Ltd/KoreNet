#!/usr/bin/env python3
"""Execute USD 100,000 BoFA treasury T+0 internal journal to MLG IOLTA with Pay Pack."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

AMOUNT_USD = 100_000.00
SOURCE_ACCOUNT = "4881349780280985"
DESTINATION_ACCOUNT = "138135116634"
API_URL = os.getenv(
    "KORENET_JOURNAL_API_URL",
    "https://api.korenet.cloud/api/v1/treasury/journal-entry",
)
OUTPUT_DIR = Path(
    os.getenv(
        "KORENET_EVIDENCE_DIR",
        f"bofa_mlg_iolta_100k_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
    )
)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TIMESTAMP = datetime.now(timezone.utc)
JOURNAL_ID = os.getenv("JOURNAL_ID", f"JNL-100K-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}")
KORE_ID = os.getenv("KORE_ID", f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}")
UETR = os.getenv("UETR", str(uuid.uuid4()))
TRN = os.getenv("TRN", f"JNL-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}")


def _lick_headers(payload: Dict[str, Any]) -> Dict[str, str]:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

    key = os.getenv("LICK_HMAC_SECRET") or fetch_lick_hmac_key_from_azure()
    if not key:
        raise RuntimeError("LICK HMAC key unavailable; refusing to proceed.")
    ts = str(int(time.time()))
    canonical = payload["journalId"] + "\n" + ts
    sig = hmac.new(key.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "x-lick-signature": sig,
        "x-lick-ts": ts,
        "x-sentinel-trace": payload["uetr"],
    }
    token = os.getenv("JWT_BEARER") or os.getenv("KORENET_PROD_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def build_payload() -> Dict[str, Any]:
    return {
        "journalId": JOURNAL_ID,
        "journalType": "INTERNAL_BANK_JOURNAL_ENTRY",
        "sourceAccount": SOURCE_ACCOUNT,
        "sourceAccountHolder": "KORE COLLECTIVE PTY LTD",
        "destinationAccount": DESTINATION_ACCOUNT,
        "destinationAccountHolder": "MEDIA LAW GROUP IOLTA",
        "amount": AMOUNT_USD,
        "currency": "USD",
        "purpose": "Legal Fees",
        "reference": "Kore Collective",
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "settlement": "T+0",
        "ioltaDesignation": True,
        "settlementRail": "LOCAL_BOOK",
    }


def write_pay_pack_summary(payload: Dict[str, Any], response: Dict[str, Any]) -> Path:
    summary = {
        "transferType": "INTERNAL_BANK_JOURNAL_ENTRY",
        "amountUsd": AMOUNT_USD,
        "sourceAccount": SOURCE_ACCOUNT,
        "destinationAccount": DESTINATION_ACCOUNT,
        "journalId": payload["journalId"],
        "koreId": payload["koreId"],
        "uetr": payload["uetr"],
        "trn": payload["trn"],
        "apiResponse": response,
        "executedAt": TIMESTAMP.isoformat(),
    }
    path = OUTPUT_DIR / "execution_summary.json"
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    slip = OUTPUT_DIR / f"JOURNAL_SLIP_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.txt"
    slip.write_text(
        "\n".join(
            [
                "BANK OF AMERICA - TREASURY INTERNAL JOURNAL ENTRY",
                f"Amount: USD {AMOUNT_USD:,.2f}",
                f"From: {SOURCE_ACCOUNT} (Kore Collective Treasury)",
                f"To: {DESTINATION_ACCOUNT} (Media Law Group IOLTA)",
                f"Journal ID: {payload['journalId']}",
                f"Posting Ref: {response.get('postingReference', 'N/A')}",
                f"Status: {response.get('status', 'N/A')}",
                f"Mode: {response.get('mode', 'N/A')}",
            ]
        ),
        encoding="utf-8",
    )
    return path


def main() -> int:
    payload = build_payload()
    logger.info("Submitting USD 100,000 BoFA treasury journal to %s", API_URL)
    resp = requests.post(API_URL, json=payload, headers=_lick_headers(payload), timeout=120)
    try:
        body = resp.json()
    except ValueError:
        logger.error("Non-JSON response (%s): %s", resp.status_code, resp.text[:500])
        return 1

    summary_path = write_pay_pack_summary(payload, body)
    logger.info("Evidence written to %s", OUTPUT_DIR)

    if resp.status_code != 200:
        logger.error("Journal rejected: HTTP %s — %s", resp.status_code, body)
        return 1
    if body.get("mode") != "api_2xx" or body.get("status") != "POSTED":
        logger.error("Journal not posted: %s", body)
        return 1

    logger.info("Journal POSTED — postingReference=%s summary=%s", body.get("postingReference"), summary_path)
    print(json.dumps(body, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

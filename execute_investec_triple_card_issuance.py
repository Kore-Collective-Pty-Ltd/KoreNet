#!/usr/bin/env python3
"""
Execute Triple Card Issuance for all 34 Investec Accounts
Issues 3 cards per account (102 total):
  1. Investec Premier Card          (Visa)
  2. Visa Infinite Card             (Visa Infinite Signature)
  3. Mastercard World Elite Black   (Mastercard)

Endpoint: POST https://api.korenet.cloud/api/investec/InvestecOnboarding/issue-card
Auth:      LICK HMAC-SHA256 + Bearer JWT
"""

import os
import sys
import json
import hmac
import hashlib
import base64
import time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
ENDPOINT_PATH  = "/api/investec/InvestecOnboarding/issue-card"
ENDPOINT_URL   = f"{KORENET_API_URL}{ENDPOINT_PATH}"

JWT_BEARER     = os.getenv("JWT_BEARER", "")
LICK_HMAC_KEY  = os.getenv("LICK_HMAC_KEY") or os.getenv("KORE_LICK_HMAC_KEY", "")

INPUT_FILE  = os.path.join(os.path.dirname(__file__), "investec_34_accounts_with_cards_20260404_132212.json")
TIMESTAMP   = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), f"investec_card_issuance_results_{TIMESTAMP}.json")

DELIVERY_ADDRESS = {
    "street":     "4 Benson Place",
    "unit":       "",
    "city":       "Northcliff",
    "province":   "Gauteng",
    "postalCode": "2195",
    "country":    "South Africa"
}

CARD_DEFINITIONS = [
    {
        "cardType":    "Investec Premier Card",
        "cardProgram": "Investec Premier Private Client",
        "cardNetwork": "Visa",
        "productCode": "PREMIER",
        "spendingLimit":    10_000_000,
        "cashAdvanceLimit":  2_000_000,
    },
    {
        "cardType":    "Visa Infinite Card",
        "cardProgram": "Visa Infinite Signature",
        "cardNetwork": "Visa",
        "productCode": "VISA-INF",
        "spendingLimit":    25_000_000,
        "cashAdvanceLimit":  5_000_000,
    },
    {
        "cardType":    "Mastercard World Elite Black Series",
        "cardProgram": "Mastercard World Elite Black Series",
        "cardNetwork": "Mastercard",
        "productCode": "MC-WLBK",
        "spendingLimit":    25_000_000,
        "cashAdvanceLimit":  5_000_000,
    },
]

MAX_WORKERS  = 6
REQUEST_TIMEOUT = 60

# ---------------------------------------------------------------------------
# LICK Auth
# ---------------------------------------------------------------------------
def _lick_signature(method: str, path: str, body: str, timestamp: str) -> str:
    payload = f"{method}|{path}|{timestamp}|{body}"
    key_bytes = base64.b64decode(LICK_HMAC_KEY)
    sig = hmac.new(key_bytes, payload.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(sig).decode("utf-8")


def _headers(body_json: str) -> Dict[str, str]:
    ts  = datetime.now(timezone.utc).isoformat()
    sig = _lick_signature("POST", ENDPOINT_PATH, body_json, ts) if LICK_HMAC_KEY else ""
    h = {
        "Content-Type":     "application/json",
        "X-LICK-Timestamp": ts,
        "X-LICK-Universal": "true",
        "X-LICK-Sovereign": "true",
    }
    if sig:
        h["X-LICK-Signature"] = sig
    if JWT_BEARER:
        h["Authorization"] = f"Bearer {JWT_BEARER}"
    return h


# ---------------------------------------------------------------------------
# Core issuance
# ---------------------------------------------------------------------------
def issue_card(account_id: str, cardholder_name: str, card_def: Dict[str, Any]) -> Dict[str, Any]:
    payload = {
        "accountId":          account_id,
        "cardholderName":     cardholder_name,
        "cardType":           card_def["cardType"],
        "cardNetwork":        card_def["cardNetwork"],
        "cardProgram":        card_def["cardProgram"],
        "productCode":        card_def["productCode"],
        "spendingLimit":      card_def["spendingLimit"],
        "cashAdvanceLimit":   card_def["cashAdvanceLimit"],
        "currency":           "ZAR",
        "internationalEnabled": True,
        "contactlessEnabled":   True,
        "deliveryAddress":    DELIVERY_ADDRESS,
    }
    body_json = json.dumps(payload, separators=(",", ":"))

    try:
        resp = requests.post(
            ENDPOINT_URL,
            data=body_json,
            headers=_headers(body_json),
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 200:
            result = resp.json()
            result["_issued"] = True
            result["_productCode"] = card_def["productCode"]
            return result
        else:
            return {
                "_issued":      False,
                "_productCode": card_def["productCode"],
                "error":        resp.text,
                "status_code":  resp.status_code,
            }
    except Exception as exc:
        return {
            "_issued":      False,
            "_productCode": card_def["productCode"],
            "error":        str(exc),
        }


def process_account(account: Dict[str, Any]) -> Dict[str, Any]:
    entity      = account.get("entity", account.get("accountNumber", "UNKNOWN"))
    account_id  = account.get("accountId", "")
    cardholder  = account.get("entity", entity)

    print(f"  [START] {entity}")
    issued_cards = []

    for card_def in CARD_DEFINITIONS:
        result = issue_card(account_id, cardholder, card_def)
        status = "✓" if result.get("_issued") else "✗"
        print(f"    {status} {card_def['cardType']} — {entity}")
        issued_cards.append(result)
        time.sleep(0.1)          # avoid burst throttling

    success_count = sum(1 for c in issued_cards if c.get("_issued"))

    return {
        "entity":          entity,
        "accountId":       account_id,
        "accountNumber":   account.get("accountNumber", ""),
        "koreId":          account.get("koreId", ""),
        "issuedCards":     issued_cards,
        "cardsIssued":     success_count,
        "cardsFailed":     len(CARD_DEFINITIONS) - success_count,
        "allSuccess":      success_count == len(CARD_DEFINITIONS),
        "processedAt":     datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("=" * 80)
    print("INVESTEC TRIPLE CARD ISSUANCE — 34 ACCOUNTS × 3 CARDS = 102 CARDS")
    print("=" * 80)
    print(f"API Endpoint : {ENDPOINT_URL}")
    print(f"Input file   : {INPUT_FILE}")
    print(f"Output file  : {OUTPUT_FILE}")
    print(f"Auth         : LICK={'YES' if LICK_HMAC_KEY else 'NO'} | JWT={'YES' if JWT_BEARER else 'NO'}")
    print(f"Cards/account: {', '.join(c['cardType'] for c in CARD_DEFINITIONS)}")
    print("=" * 80)

    if not os.path.exists(INPUT_FILE):
        print(f"ERROR: Input file not found: {INPUT_FILE}")
        sys.exit(1)

    with open(INPUT_FILE) as f:
        accounts = json.load(f)

    print(f"\nLoaded {len(accounts)} accounts. Issuing {len(accounts) * len(CARD_DEFINITIONS)} cards...\n")

    results   = []
    start_ts  = time.time()

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(process_account, acct): acct for acct in accounts}
        for future in as_completed(futures):
            results.append(future.result())

    elapsed = time.time() - start_ts
    total_issued  = sum(r["cardsIssued"] for r in results)
    total_failed  = sum(r["cardsFailed"] for r in results)
    all_ok        = all(r["allSuccess"] for r in results)

    print("\n" + "=" * 80)
    print("ISSUANCE COMPLETE")
    print("=" * 80)
    print(f"  Accounts processed : {len(results)}")
    print(f"  Cards issued       : {total_issued}")
    print(f"  Cards failed       : {total_failed}")
    print(f"  Overall status     : {'ALL SUCCESS' if all_ok else 'PARTIAL FAILURE'}")
    print(f"  Elapsed            : {elapsed:.1f}s")

    # Detailed failure list
    if total_failed:
        print("\n  FAILURES:")
        for r in results:
            for card in r["issuedCards"]:
                if not card.get("_issued"):
                    print(f"    ✗ {r['entity']} | {card['_productCode']} | {card.get('error','?')}")

    output = {
        "workflow":      "investec_triple_card_issuance",
        "executedAt":    datetime.now(timezone.utc).isoformat(),
        "totalAccounts": len(results),
        "totalCards":    len(accounts) * len(CARD_DEFINITIONS),
        "cardsIssued":   total_issued,
        "cardsFailed":   total_failed,
        "allSuccess":    all_ok,
        "elapsedSeconds": round(elapsed, 2),
        "cardPrograms": [c["cardType"] for c in CARD_DEFINITIONS],
        "accounts":      results,
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n  Results saved → {OUTPUT_FILE}")
    print("=" * 80)

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())

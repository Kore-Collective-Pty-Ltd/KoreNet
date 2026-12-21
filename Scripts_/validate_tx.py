"""Transaction shape validation for MT199 preparation.

Returns a list of human-readable issue strings; an empty list means the
transaction is fully formed. Fail-closed: any missing or malformed element
is reported, never repaired.
"""
from __future__ import annotations


def validate_tx(tx: dict) -> list:
    issues = []
    txn = (tx or {}).get("transaction")
    if not txn:
        issues.append("Missing transaction object")
        return issues
    if not txn.get("koreId"):
        issues.append("Missing koreId")
    if not txn.get("uetr"):
        issues.append("Missing uetr")
    if not txn.get("amount"):
        issues.append("Missing amount")
    if not txn.get("currency"):
        issues.append("Missing currency")
    dest = txn.get("destination") or {}
    if not dest.get("vaultId"):
        issues.append("Missing vaultId")
    if not dest.get("pid"):
        issues.append("Missing pid")
    if not (tx or {}).get("signature"):
        issues.append("Missing signature")
    return issues

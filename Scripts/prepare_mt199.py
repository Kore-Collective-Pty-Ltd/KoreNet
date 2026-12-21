"""MT199 free-format confirmation message preparation.

Pure formatting: renders a validated KoreNet transaction into the MT199
free-text layout used for bank-facing confirmation advice. No network, no
ledger, no authority - the message is evidence text only.
"""
from __future__ import annotations


def prepare_mt199(tx: dict) -> str:
    txn = (tx or {}).get("transaction") or {}
    dest = txn.get("destination") or {}
    lines = [
        "MT199 CONFIRMATION ADVICE",
        f"KoreID: {txn.get('koreId', '')}",
        f"UETR: {txn.get('uetr', '')}",
        f"Amount: {txn.get('amount', '')} {txn.get('currency', '')}",
        f"VaultID: {dest.get('vaultId', '')}",
        f"PID: {dest.get('pid', '')}",
    ]
    sig = (tx or {}).get("signature") or {}
    if sig:
        lines.append(f"SignedAt: {sig.get('timestamp', '')}")
    return chr(10).join(lines)

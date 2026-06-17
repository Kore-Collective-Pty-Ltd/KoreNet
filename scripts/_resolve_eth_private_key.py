"""Normalize Ethereum private key from hex or base64 Key Vault formats."""
from __future__ import annotations

import base64


def normalize_private_key(raw: str) -> str:
    raw = (raw or "").strip()
    if raw.startswith("0x") and len(raw) == 66:
        return raw
    if len(raw) == 64 and all(c in "0123456789abcdefABCDEF" for c in raw):
        return raw if raw.startswith("0x") else raw
    try:
        dec = base64.b64decode(raw)
        if len(dec) == 32:
            return dec.hex()
        if len(dec) == 64:
            txt = dec.decode("ascii", errors="ignore")
            if len(txt) == 64 and all(c in "0123456789abcdefABCDEF" for c in txt):
                return txt
    except Exception:
        pass
    return raw

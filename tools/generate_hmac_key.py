import os
import sys
import json
import base64
import secrets
import hashlib
import hmac
from datetime import datetime, timezone


def new_hmac_key(bits: int = 256) -> bytes:
    if bits % 8 != 0:
        raise ValueError("bits must be a multiple of 8")
    return secrets.token_bytes(bits // 8)


def fingerprint(key_bytes: bytes) -> str:
    return hashlib.sha256(key_bytes).hexdigest()


def main():
    name = os.getenv("HMAC_KEY_NAME") or (
        sys.argv[1] if len(sys.argv) > 1 else "cryptohost-remote"
    )
    size_bits = int(
        os.getenv("HMAC_KEY_BITS") or (sys.argv[2] if len(sys.argv) > 2 else 256)
    )
    key = new_hmac_key(size_bits)
    b64 = base64.b64encode(key).decode("ascii")
    b64url = base64.urlsafe_b64encode(key).rstrip(b"=").decode("ascii")
    fp = fingerprint(key)
    now = datetime.now(timezone.utc).isoformat()

    out = {
        "name": name,
        "algorithm": "HMAC-SHA256",
        "size_bits": size_bits,
        "created_utc": now,
        "key_base64": b64,
        "key_base64url": b64url,
        "sha256_fingerprint": fp,
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()

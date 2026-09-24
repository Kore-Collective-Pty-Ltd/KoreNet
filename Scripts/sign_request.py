import subprocess
import hmac
import hashlib
import base64
import sys
from datetime import datetime, timezone
import shlex
import json

VAULT_NAME = "koreconfigsa"
SECRET_HMAC = "KORE_LICK_HMAC_KEY"
SECRET_API_URL = "KORE_LICK_API_URL"


def fetch_secret(vault_name, secret_name):
    cmd = [
        "az",
        "keyvault",
        "secret",
        "show",
        "--vault-name",
        vault_name,
        "--name",
        secret_name,
        "--query",
        "value",
        "-o",
        "tsv",
    ]
    try:
        value = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode().strip()
    except subprocess.CalledProcessError as e:
        print(e.output.decode())
        sys.exit(1)
    if not value:
        raise SystemExit(1)
    return value


def sign_request(secret: bytes, body: str, ts: str, encoding="hex"):
    message = (body + ts).encode()
    sig = hmac.new(secret, message, hashlib.sha256).digest()
    if encoding == "hex":
        return sig.hex()
    if encoding == "base64":
        return base64.b64encode(sig).decode()
    raise ValueError("Unsupported encoding")


if __name__ == "__main__":
    hmac_key = fetch_secret(VAULT_NAME, SECRET_HMAC).encode()
    api_url = fetch_secret(VAULT_NAME, SECRET_API_URL)
    if not sys.stdin.isatty():
        body = sys.stdin.read().strip()
    else:
        body = '{"amount":100,"currency":"USD"}'
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    signature = sign_request(hmac_key, body, ts, encoding="hex")
    headers = {
        "x-lick-ts": ts,
        "x-lick-sig": signature,
        "content-type": "application/json",
    }
    print(
        json.dumps(
            {
                "api_url": api_url,
                "headers": headers,
                "curl": ["curl", "-X", "POST", api_url]
                + sum([["-H", f"{k}: {v}"] for k, v in headers.items()], [])
                + ["-d", body],
            },
            ensure_ascii=False,
        )
    )

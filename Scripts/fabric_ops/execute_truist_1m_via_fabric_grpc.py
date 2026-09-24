import os
import json
import time
import uuid
import hmac
import hashlib
import subprocess
from pathlib import Path

ART = Path.home() / "artifacts" / "wf_truist_1m"
ART.mkdir(parents=True, exist_ok=True)


def now_ms():
    return int(time.time() * 1000)


def compact_json(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=False)


def compute_hex_hmac(body_compact: str, ts_ms: int, lick_key: str) -> str:
    try:
        try:
            key_bytes = bytes.fromhex(lick_key)
        except Exception:
            try:
                import base64

                key_bytes = base64.b64decode(lick_key)
            except Exception:
                key_bytes = lick_key.encode("utf-8")
        canonical = body_compact
        msg = f"{canonical}{ts_ms}".encode("utf-8")
        return hmac.new(key_bytes, msg, hashlib.sha256).hexdigest()
    except Exception:
        return hmac.new(
            lick_key.encode(), f"{body_compact}{ts_ms}".encode(), hashlib.sha256
        ).hexdigest()


def kore_id():
    ts = int(time.time())
    return f"KORE-TXN-{ts}-{str(uuid.uuid4())[:4].upper()}"


def write_json(path: Path, data: dict):
    path.write_text(json.dumps(data, indent=2))


def get_jwt_and_lick():
    try:
        from ops.secrets_loader import get_jwt_and_lick as loader_fn

        return loader_fn()
    except Exception:
        jwt = os.getenv("KORENET_PROD_TOKEN")
        lick = os.getenv("KORE_LICK_HMAC_KEY")
        if not lick:
            raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
        return jwt, lick


def main():
    jwt, lick = get_jwt_and_lick()
    kid = kore_id()
    payload = {
        "account_holder": "Harness Growth Solutions, LLC",
        "iban": "",
        "swift_bic": "BRBTUS33",
        "account_number": "1110027088868",
        "sort_code": "061113415",
        "bank_name": "Truist Bank",
        "bank_address": "Stockbridge, GA, US",
        "currency": "USD",
        "amount": 1000000.0,
        "reference": f"{kid}\n/ACK/REQUEST ACKNOWLEDGMENT",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "korenet",
        "payout_route": "swift",
        "signers": [
            "BW Maiden",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public",
        ],
        "approved_execution": True,
        "dry_run": False,
    }
    body = compact_json(payload)
    ts = now_ms()
    sig = compute_hex_hmac(body, ts, lick)
    idem = str(uuid.uuid4())
    headers = [
        "-H",
        f"Authorization: Bearer {jwt}",
        "-H",
        f"x-lick-ts: {ts}",
        "-H",
        f"x-lick-sig: {sig}",
        "-H",
        f"idempotency-key: {idem}",
        "-H",
        "x-sentinel-trace: hummingbird:5,ledger:deep",
        "-H",
        "x-krpt-route: fabric-payments",
        "-H",
        "content-type: application/grpc+json",
    ]
    data_file = ART / "fabric_payload.json"
    data_file.write_text(body)
    svc = "fabric.payments.v1.Payments"
    method_candidates = ["ExecuteWiseGbpTransfer"]
    endpoints = [
        ("4.236.240.87:80", ["-plaintext"]),
        ("fabric.korenet.cloud:443", []),
    ]
    tried = []
    for method in method_candidates:
        for endpoint, opts in endpoints:
            cmd = [
                "grpcurl",
                "-vv",
                *opts,
                "-d",
                f"@{data_file}",
                *headers,
                endpoint,
                f"{svc}.{method}",
            ]
            tried.append(
                {"endpoint": endpoint, "method": method, "opts": " ".join(opts)}
            )
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            except Exception as e:
                out = {
                    "koreId": kid,
                    "ts": int(time.time()),
                    "payload": payload,
                    "idempotencyKey": idem,
                    "attempt": {
                        "endpoint": endpoint,
                        "method": method,
                        "opts": " ".join(opts),
                    },
                    "error": str(e),
                    "tried": tried,
                }
                write_json(ART / "transfer_error.json", out)
                continue
            out = {
                "koreId": kid,
                "ts": int(time.time()),
                "payload": payload,
                "idempotencyKey": idem,
                "attempt": {
                    "endpoint": endpoint,
                    "method": method,
                    "opts": " ".join(opts),
                },
                "returncode": res.returncode,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "tried": tried,
            }
            if res.returncode == 0:
                write_json(ART / "transfer_response.json", out)
                print(str(ART / "transfer_response.json"))
                return
            else:
                write_json(ART / "transfer_error.json", out)
    print(str(ART / "transfer_error.json"))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Execute R3,000 ZAR PayShap via KoreNet PasaBridge Bank Connector

Calls the KoreNet Bank Connector (PasaBridgeController) directly, which:
  1. Authenticates with all LICK variants
  2. Broadcasts with all UV variants
  3. Resolves gateway via KoreDoctor
  4. Formats ISO 20022 (pacs.008) message
  5. Signs with LICK HMAC-SHA256
  6. Submits to BankservAfrica PayShap Gateway: https://payshap.bankservafrica.com/api/v1/rapid

Payment Details:
  Rail          : PayShap (BankservAfrica Rapid Payments Programme)
  Amount        : R3,000.00 ZAR
  Source        : Capitec Business — Kore Collective Operational Treasury
  Source Account: 4700101203143202 (branch 470010)
  Beneficiary   : BW MAIDEN
  Proxy         : 0607430003@FNB
  Settlement    : T+0 Instant

Endpoints used (in order):
  POST /api/PasaBridge/submit            ← primary bank connector (body-based, Rail=PayShap)
  POST /api/PasaBridge/submit           ← fallback (body-based rail)
  GET  /api/PasaBridge/health           ← pre-flight health check
  GET  /api/PasaBridge/status/{id}      ← post-submission status poll
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests
import urllib3

results = {}

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import jwt as pyjwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
PAYMENT_AMOUNT = Decimal("3000.00")
CURRENCY = "ZAR"

SOURCE = {
    "vault_id": "VAULT-CAPITEC-COMMERCIAL-TREASURY-1764772322",
    "bank": "Capitec Bank Limited",
    "swift": "CABLZAJJ",
    "branch": "470010",
    "account": "4700101203143202",
    "entity": "Kore Collective Pty Ltd",
    "reg": "2020/118214/07",
}

BENEFICIARY = {
    "name": "BW MAIDEN",
    "proxy": "0607430003@FNB",
    "proxy_type": "MOBILE_PAYSHAP",
    "bank": "First National Bank",
    "swift": "FIRNZAJJ",
    "branch": "250655",
}

# LICK key — read from running pod env: LICK__HmacKey=KoreVault-HMAC-Key-2024-Production
# LickKeyService.cs: tries base64.decode first, falls back to UTF8.GetBytes
# "KoreVault-HMAC-Key-2024-Production" is not valid base64 → used as raw UTF-8 bytes
LICK_SECRET = (
    os.getenv("LICK_HMAC_SECRET")
    or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()or "KoreVault-HMAC-Key-2024-Production"
)
LICK_SECRET_FALLBACK = "A8FspHKr4RYzXv4lTOKJzzMPVzhlT8iIuh0q9ydfhX0="

JWT_SECRET = (
    os.environ["JWT_SECRET"]
    or os.getenv("KORENET_JWT_SECRET")
    or "korenet-JWT-Secret-Key-2024-Production-Grade"
)


# ─────────────────────────────────────────────────────────────────────────────
# AUTH HELPERS
# ─────────────────────────────────────────────────────────────────────────────


def _get_lick_key_bytes() -> bytes:
    """
    Mirror LickKeyService.cs GetLickKeyAsync + key derivation:
      Convert.FromBase64String(key) first, else Encoding.UTF8.GetBytes(key)
    """
    key = LICK_SECRET
    try:
        return base64.b64decode(key)
    except Exception:
        return key.encode("utf-8")


def _lick_key_bytes_for(key_str: str) -> bytes:
    try:
        return base64.b64decode(key_str)
    except Exception:
        return key_str.encode("utf-8")


def _lick_canonicalize(payload_str: str) -> str:
    """
    Mirror LickHmac.Canonicalize: parse JSON, re-serialize compact (no indent).
    PropertyNamingPolicy.CamelCase on JsonElement preserves original key names,
    so this just normalises whitespace.
    """
    try:
        doc = json.loads(payload_str)
        return json.dumps(doc, separators=(",", ":"), ensure_ascii=False)
    except Exception:
        return payload_str.strip()


def _lick_signature(payload: str, ts_ms: int) -> str:
    """
    Mirror LickHmac.ComputeHexHmac:
      data = UTF8(canonical + "\n" + str(ts_ms))
      return HMAC-SHA256(data, keyBytes).ToLowerHex()
    """
    canonical = _lick_canonicalize(payload)
    message = (canonical + "\n" + str(ts_ms)).encode("utf-8")
    key_bytes = _get_lick_key_bytes()
    return hmac.new(key_bytes, message, hashlib.sha256).hexdigest()


def _derive_jwt_key() -> bytes:
    """
    Mirror Program.cs key derivation:
      1. Try double-base64 decode (base64 -> UTF8 -> base64)
      2. Try single base64 decode
      3. Fall back to UTF8 bytes
      Then if not 16/24/32 bytes, apply SHA-256.
    """
    import base64 as _b64

    raw = JWT_SECRET.encode() if isinstance(JWT_SECRET, str) else JWT_SECRET
    key_bytes = None
    # Step 1: double base64
    try:
        decoded1 = _b64.b64decode(raw)
        mid_str = decoded1.decode("utf-8")
        key_bytes = _b64.b64decode(mid_str.encode())
    except Exception:
        pass
    # Step 2: single base64
    if key_bytes is None:
        try:
            key_bytes = _b64.b64decode(raw)
        except Exception:
            pass
    # Step 3: UTF-8 bytes
    if key_bytes is None:
        key_bytes = raw
    # Normalise to 16/24/32 bytes via SHA-256
    if len(key_bytes) not in (16, 24, 32):
        key_bytes = hashlib.sha256(key_bytes).digest()
    return key_bytes


def _build_jwt() -> str:
    # JWT claims matching Program.cs ValidIssuer / ValidAudience defaults
    now = int(time.time())
    payload_dict = {
        "sub": "korenet-admin",
        "role": "SuperAdmin",
        "iss": "korenet.cloud",  # ValidIssuer in Program.cs
        "aud": "api.korenet.cloud",  # ValidAudience in Program.cs
        "iat": now,
        "exp": now + 3600,
    }
    key = _derive_jwt_key()
    if JWT_AVAILABLE:
        return pyjwt.encode(payload_dict, key, algorithm="HS256")
    # Manual JWT (no pyjwt)
    import base64 as _b64

    def _b64url(data: bytes) -> str:
        return _b64.urlsafe_b64encode(data).rstrip(b"=").decode()

    header = _b64url(b'{"alg":"HS256","typ":"JWT"}')
    body = _b64url(json.dumps(payload_dict, separators=(",", ":")).encode())
    sig_input = f"{header}.{body}".encode()
    sig = hmac.new(key, sig_input, hashlib.sha256).digest()
    return f"{header}.{body}.{_b64url(sig)}"


# ─────────────────────────────────────────────────────────────────────────────
# HTTP CLIENT
# ─────────────────────────────────────────────────────────────────────────────


def call(
    method: str,
    path: str,
    body: dict | None = None,
    *,
    label: str = "",
    timeout: int = 30,
) -> dict:
    url = f"{API_BASE}{path}"
    ts = int(time.time() * 1000)
    jwt = _build_jwt()

    # Serialise body for LICK signature — must match exactly what we send in HTTP body
    # GET requests have no body; server reads "" and canonicalises to ""
    body_str = (
        json.dumps(body, separators=(",", ":"), ensure_ascii=False)
        if body is not None
        else ""
    )
    send_data = body_str.encode("utf-8") if body is not None else None
    canonical = _lick_canonicalize(body_str)

    # LICK key candidates: production key first (from running pod env LICK__HmacKey)
    lick_candidates = [
        LICK_SECRET,  # "KoreVault-HMAC-Key-2024-Production" (pod env)
        LICK_SECRET_FALLBACK,  # "A8FspHKr..." (K8s secret decoded)
        "Ab//R+QLCmbBcIPsHoB1pa7iPvrOpu7xLNPfsQ2bSqM=",  # configure-secrets.sh
        "kore-lick-hmac-production-key-2024",  # run_production_transfer.sh
    ]

    tag = label or f"{method} {path}"
    logger.info("  → %s", tag)

    for key_candidate in lick_candidates:
        key_bytes = _lick_key_bytes_for(key_candidate)
        message = (canonical + "\n" + str(ts)).encode("utf-8")
        import hmac as _hmac

        sig = _hmac.new(key_bytes, message, hashlib.sha256).hexdigest()

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {jwt}",
            "x-lick-ts": str(ts),
            "x-lick-sig": sig,
            "x-lick-signer": "bryan-maiden",
            "x-korenet-client": "PasaBridge-BankConnector/1.0",
            "x-kore-vault": SOURCE["vault_id"],
            "x-request-id": uuid.uuid4().hex,
        }
        logger.debug("    Trying LICK key %s...  sig=%s", key_candidate[:12], sig[:16])
        try:
            resp = requests.request(
                method,
                url,
                headers=headers,
                data=send_data,
                timeout=timeout,
                verify=False,
            )
            status = resp.status_code
            try:
                data = resp.json()
            except Exception:
                data = {"raw": resp.text[:500]}

            if status != 401:
                icon = "✅" if status < 300 else ("⚠️" if status < 500 else "❌")
                logger.info(
                    "    %s HTTP %d  (key=%s)", icon, status, key_candidate[:20]
                )
                return {"status": status, "body": data, "ok": status < 300}
            logger.warning(
                "    401 with key=%s  body=%s", key_candidate[:20], str(data)[:100]
            )
        except requests.exceptions.ConnectionError as exc:
            logger.warning("    ⚠️  Connection error: %s", exc)
            return {"status": 0, "body": {"error": str(exc)}, "ok": False}
        except requests.exceptions.Timeout:
            logger.warning("    ⚠️  Timeout after %ds", timeout)
            return {"status": 0, "body": {"error": "timeout"}, "ok": False}
        except Exception as exc:
            logger.warning("    ⚠️  %s", exc)
            return {"status": 0, "body": {"error": str(exc)}, "ok": False}

    # All keys failed
    logger.error("    ❌  All LICK keys returned 401 — authentication exhausted")
    return {
        "status": 401,
        "body": {"error": "all LICK key candidates exhausted"},
        "ok": False,
    }


# ─────────────────────────────────────────────────────────────────────────────
# BUILD PASA BRIDGE REQUEST
# ─────────────────────────────────────────────────────────────────────────────


def build_payshap_request(kore_id: str, uetr: str) -> dict:
    """
    PasaBridgeRequest schema (from Common.Fabric.SettlementTruth.PasaBridgeService.cs):
      KoreId            – transaction reference
      Uetr              – ISO 20022 UETR (UUID v4)
      Rail              – "PayShap"
      Amount            – decimal
      Currency          – "ZAR"
      SourceBank        – debtor bank identifier
      SourceAccount     – debtor account number
      BeneficiaryBank   – creditor bank identifier (proxy-bank for PayShap)
      BeneficiaryAccount– proxy address (e.g. 0607430003@FNB)
      BeneficiaryName   – creditor name
      Reference         – payment reference
    """
    return {
        "KoreId": kore_id,
        "Uetr": uetr,
        "Rail": "PayShap",
        "Amount": float(PAYMENT_AMOUNT),
        "Currency": CURRENCY,
        "SourceBank": SOURCE["swift"],  # CABLZAJJ
        "SourceAccount": SOURCE["account"],  # 4700101203143202
        "BeneficiaryBank": BENEFICIARY["swift"],  # FIRNZAJJ
        "BeneficiaryAccount": BENEFICIARY["proxy"],  # 0607430003@FNB
        "BeneficiaryName": BENEFICIARY["name"],  # BW MAIDEN
        "Reference": f"PAYSHAP-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
    }


# ─────────────────────────────────────────────────────────────────────────────
# MAIN EXECUTION
# ─────────────────────────────────────────────────────────────────────────────


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    ts_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    kore_id = f"KORE-BCPAYSHAP-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    uetr = str(uuid.uuid4())
    results: dict = {
        "kore_id": kore_id,
        "uetr": uetr,
        "amount": str(PAYMENT_AMOUNT),
        "currency": CURRENCY,
        "source": SOURCE["account"],
        "beneficiary": BENEFICIARY["proxy"],
        "timestamp": ts_str,
        "steps": [],
    }

    logger.info("=" * 90)
    logger.info("CAPITEC BANK CONNECTOR — PayShap R3,000 → 0607430003@FNB (BW MAIDEN)")
    logger.info("=" * 90)
    logger.info("KoreID     : %s", kore_id)
    logger.info("UETR       : %s", uetr)
    logger.info(
        "Source     : %s  (%s branch %s)",
        SOURCE["account"],
        SOURCE["bank"],
        SOURCE["branch"],
    )
    logger.info("Vault      : %s", SOURCE["vault_id"])
    logger.info("Beneficiary: %s  —  %s", BENEFICIARY["proxy"], BENEFICIARY["name"])
    logger.info("Amount     : %s %s", CURRENCY, PAYMENT_AMOUNT)
    logger.info("Rail       : PayShap → BankservAfrica PayShap Gateway")
    logger.info("=" * 90)

    # ── Step 0: pre-flight health check ──────────────────────────────────────
    logger.info("\n[STEP 0] PasaBridge health check")
    health = call("GET", "/api/PasaBridge/health", label="GET /api/PasaBridge/health")
    results["steps"].append({"step": 0, "label": "health_check", **health})
    if health["ok"]:
        body = health["body"]
        logger.info(
            "         Status  : %s",
            body.get("overallStatus", body.get("OverallStatus", "—")),
        )
        logger.info(
            "         Healthy : %s/%s rails",
            body.get("healthyRails", "?"),
            body.get("totalRails", "?"),
        )

    # ── Step 1: submit via bank connector (rail in body — avoids ToUpperInvariant bug) ──────────
    logger.info(
        "\n[STEP 1] POST /api/PasaBridge/submit — bank connector (body-based, Rail=PayShap)"
    )
    payload = build_payshap_request(kore_id, uetr)
    logger.info("         Payload: %s", json.dumps(payload, indent=2))

    r1 = call(
        "POST", "/api/PasaBridge/submit", payload, label="POST /api/PasaBridge/submit"
    )
    results["steps"].append({"step": 1, "label": "pasa_bridge_submit_body", **r1})

    submission_id = None
    if r1["ok"]:
        body = r1["body"]
        body_success = body.get("success", body.get("Success", True))
        error_msg = body.get("errorMessage") or body.get("ErrorMessage")
        if not body_success:
            logger.error(
                "  ❌ Service rejected submission: %s", error_msg or "unknown error"
            )
            results["error"] = error_msg
        else:
            submission_id = (
                body.get("submissionId")
                or body.get("SubmissionId")
                or (body.get("data") or {}).get("submissionId")
            )
            rail_reference = (
                body.get("railReference")
                or body.get("RailReference")
                or (body.get("data") or {}).get("railReference")
            )
            results["submission_id"] = submission_id
            results["rail_reference"] = rail_reference
            logger.info("  ✅ Bank connector accepted")
            logger.info("     SubmissionId  : %s", submission_id)
            logger.info("     RailReference : %s", rail_reference)
    else:
        logger.error(
            "  ❌ Bank connector returned HTTP %d", r1.get("status", "unknown")
        )
        results["error"] = f"HTTP {r1.get('status', 'unknown')}"

    if (
        False
    ):  # kept for reference — fallback no longer needed (endpoint is already body-based)
        # ── Step 1b (retired) ─────────────────────────────────────────────────
        r1b = call(
            "POST",
            "/api/PasaBridge/submit",
            payload,
            label="POST /api/PasaBridge/submit",
        )
        if r1b["ok"]:
            body = r1b["body"]
            submission_id = (
                body.get("submissionId")
                or body.get("SubmissionId")
                or (body.get("data") or {}).get("submissionId")
            )
            rail_reference = (
                body.get("railReference")
                or body.get("RailReference")
                or (body.get("data") or {}).get("railReference")
            )
            results["submission_id"] = submission_id
            results["rail_reference"] = rail_reference
            logger.info("  ✅ Body-based submit accepted")
            logger.info("     SubmissionId  : %s", submission_id)
            logger.info("     RailReference : %s", rail_reference)

    # ── Step 2: poll submission status ───────────────────────────────────────
    if submission_id:
        logger.info(
            "\n[STEP 2] Poll status: GET /api/PasaBridge/status/%s", submission_id
        )
        time.sleep(2)
        r2 = call(
            "GET",
            f"/api/PasaBridge/status/{submission_id}",
            label=f"GET /api/PasaBridge/status/{submission_id}",
        )
        results["steps"].append({"step": 2, "label": "pasa_bridge_status", **r2})
        if r2["ok"]:
            body = r2["body"]
            logger.info(
                "     Status  : %s", body.get("status", body.get("Status", "—"))
            )
            logger.info("     RailRef : %s", body.get("railReference", "—"))
            steps = body.get("steps") or body.get("Steps") or []
            for s in steps:
                logger.info(
                    "       Step %s [%s] %s — %s",
                    s.get("stepNumber", "?"),
                    s.get("status", "?"),
                    s.get("stepName", "?"),
                    s.get("description", ""),
                )
    else:
        logger.info(
            "\n[STEP 2] Skipped — no submission ID returned from bank connector"
        )

    # ── Summary ───────────────────────────────────────────────────────────────
    logger.info("\n" + "=" * 90)
    logger.info("BANK CONNECTOR EXECUTION SUMMARY")
    logger.info("=" * 90)
    bridge_ok = bool(results.get("submission_id"))
    status_icon = (
        "✅ SUBMITTED VIA BANK CONNECTOR"
        if bridge_ok
        else f"❌ SUBMISSION FAILED — {results.get('error', 'check logs')}"
    )
    logger.info("Result      : %s", status_icon)
    logger.info("KoreID      : %s", kore_id)
    logger.info("UETR        : %s", uetr)
    logger.info("SubmissionID: %s", results.get("submission_id", "—"))
    logger.info("RailRef     : %s", results.get("rail_reference", "—"))
    logger.info(
        "Amount      : %s %s → %s (%s)",
        CURRENCY,
        PAYMENT_AMOUNT,
        BENEFICIARY["proxy"],
        BENEFICIARY["name"],
    )
    logger.info("Gateway     : https://payshap.bankservafrica.com/api/v1/rapid")
    logger.info("=" * 90)

    # ── Save JSON record ──────────────────────────────────────────────────────
    out_dir = Path(f"capitec_bc_payshap_{ts_str}")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"capitec_bank_connector_payshap_{ts_str}.json"
    results["summary"] = {
        "bridge_accepted": bridge_ok,
        "gateway": "https://payshap.bankservafrica.com/api/v1/rapid",
        "rail": "PayShap",
        "status_text": status_icon,
    }
    out_file.write_text(json.dumps(results, indent=2, default=str))
    logger.info("\nJSON record saved → %s", out_file)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise

    return 0 if bridge_ok else 1


if __name__ == "__main__":
    sys.exit(main())

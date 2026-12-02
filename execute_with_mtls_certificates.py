#!/usr/bin/env python3
"""
Execute all 6 SWIFT transfers with mTLS certificate authentication
Uses certificates from Azure Key Vault for secure authentication
"""

import hashlib
import hmac
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone

import jwt
import requests

# Azure credentials
AZURE_USER = "bryan@korenet.cloud"
AZURE_PASS = os.environ["KORENET_SUPERADMIN_PASSWORD"]

# LICK HMAC KEY from Azure Key Vault
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_KEY = _lick_shim()
    if not LICK_HMAC_KEY:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
# Production JWT secret
JWT_SECRET = os.environ["JWT_SECRET"]




# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

def azure_login():
    """Login to Azure"""
    print("🔐 Logging into Azure...")
    result = subprocess.run(
        ["az", "login", "-u", AZURE_USER, "-p", AZURE_PASS],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        print("✅ Azure login successful")
        return True
    else:
        print(f"⚠️  Azure login failed: {result.stderr}")
        return False


def get_certificates_from_keyvault():
    """Download mTLS certificates from Azure Key Vault"""
    print("\n📥 Downloading mTLS certificates from Azure Key Vault...")

    # Certificate names in korenet-kv
    certs = {
        "wildcardcloudcert": "wildcardcloudcert",  # *.korenet.cloud wildcard
        "korenetvip": "korenetvip",  # *.korenet.vip wildcard
    }

    cert_files = {}

    for cert_name, cert_id in certs.items():
        print(f"  Downloading {cert_name}...")

        # Download certificate
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "certificate",
                "download",
                "--vault-name",
                "korenet-kv",
                "--name",
                cert_id,
                "--file",
                f"{cert_name}.pem",
                "--encoding",
                "PEM",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print(f"  ✅ {cert_name}.pem downloaded")
            cert_files[cert_name] = f"{cert_name}.pem"
        else:
            print(f"  ⚠️  Failed to download {cert_name}: {result.stderr}")

    # Also try to get private keys if available
    print("\n  Attempting to download private keys...")
    for cert_name in certs.keys():
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                "korenet-kv",
                "--name",
                cert_name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0 and result.stdout.strip():
            with open(f"{cert_name}.key", "w") as f:
                f.write(result.stdout.strip())
            print(f"  ✅ {cert_name}.key downloaded")
            cert_files[f"{cert_name}_key"] = f"{cert_name}.key"

    return cert_files


def generate_production_jwt():
    """Generate production JWT with superadmin roles"""
    payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "roles": "superadmin,vault:create,transfer:execute,blockchain:production,korevault.write,transfers.read,transfers.write",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "nbf": datetime.now(timezone.utc),
        "jti": f"prod-mtls-{int(time.time())}",
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token


def generate_lick_signature(payload_dict, timestamp_ms):
    """Generate LICK signature"""
    # Compact JSON (no spaces)
    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)

    # Canonical string: json + newline + timestamp
    canonical = f"{payload_json}\n{timestamp_ms}"

    # HMAC-SHA256 with UTF-8 key
    key = LICK_HMAC_KEY.encode("utf-8")
    signature = (
        hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest().lower()
    )

    return signature, payload_json


def execute_transfer_with_mtls(transfer_name, transfer_data, cert_files):
    """Execute transfer with mTLS authentication"""
    print(f"\n{'='*80}")
    print(f"🚀 Executing: {transfer_name}")
    print(f"{'='*80}")
    print(f"Amount: {transfer_data['amount']:,.2f} {transfer_data['currency']}")
    print(f"Beneficiary: {transfer_data['beneficiary']['accountHolder']}")
    print(f"SWIFT: {transfer_data['beneficiary']['swift']}")
    print(f"UETR: {transfer_data['uetr']}")

    # Build payload
    payload = {
        "fromVaultId": "INF-01-SOV",
        "toVaultId": transfer_data.get("toVaultId", "BENEFICIARY-VAULT"),
        "amount": transfer_data["amount"],
        "currency": transfer_data["currency"],
        "beneficiary": transfer_data["beneficiary"],
        "reference": transfer_data.get("reference", None),
        "uetr": transfer_data["uetr"],
        "settlementMode": "T+0",
        "escrowEnabled": True,
        "blockchainAnchoring": True,
    }

    timestamp_ms = int(time.time() * 1000)
    lick_sig, payload_json = generate_lick_signature(payload, timestamp_ms)
    jwt_token = generate_production_jwt()

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp_ms),
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": transfer_data["uetr"],
        "x-korenet-client": "swift-transfer-mtls/v2.0",
        "idempotency-key": transfer_data["uetr"],
    }

    # Try with mTLS certificates
    cert_path = cert_files.get("wildcardcloudcert", None)
    key_path = cert_files.get("wildcardcloudcert_key", None)

    try:
        if (
            cert_path
            and key_path
            and os.path.exists(cert_path)
            and os.path.exists(key_path)
        ):
            print(f"  Using mTLS: {cert_path} + {key_path}")
            response = _w12_post(
                "https://api.korenet.cloud/api/transfer/vault-to-vault",
                headers=headers,
                json=payload,
                cert=(cert_path, key_path),
                timeout=30,
            )
        else:
            print(f"  Using standard HTTPS (no mTLS certs available)")
            response = _w12_post(
                "https://api.korenet.cloud/api/transfer/vault-to-vault",
                headers=headers,
                json=payload,
                timeout=30,
            )

        print(f"\n  Status: {response.status_code}")
        print(f"  Response: {response.text[:500]}")

        if response.status_code == 200 or response.status_code == 201:
            print(f"  ✅ Transfer executed successfully!")
            return True
        else:
            print(f"  ⚠️  Transfer failed: {response.status_code}")
            return False

    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING ALL 6 TRANSFERS WITH mTLS CERTIFICATES")
    print("=" * 80)

    # Login to Azure
    if not azure_login():
        print("❌ Azure login failed - cannot proceed")
        return

    # Download certificates
    cert_files = get_certificates_from_keyvault()

    if not cert_files:
        print("⚠️  No certificates downloaded - proceeding without mTLS")

    # Load all transfers
    transfers = []

    transfer_files = [
        (
            "Barclays-5B-GBP",
            "BARCLAYS-BANK-(SUISSE)-SA-GBP-20251020020429.json",
            "BARCLAYS-SUISSE-FOUNDATION-5B",
        ),
        (
            "Emirates-50M-USD",
            "emirates_50m_usd_EMIRATES-USD-20251020005801.json",
            "EMIRATES-ISLAMIC-50M",
        ),
        (
            "Emirates-25M-USD",
            "EMIRATES-ISLAMIC-BANK-USD-20251020012722.json",
            "EMIRATES-ISLAMIC-25M",
        ),
        (
            "Wells-Fargo-80M-USD",
            "WELLS-FARGO-BANK-N.A.-USD-20251020013441.json",
            "WELLS-FARGO-IRON-HORSE-80M",
        ),
        (
            "JPMorgan-200M-USD",
            "JPMORGAN-CHASE-BANK-N.A.-USD-20251020014336.json",
            "JPMORGAN-200M",
        ),
        (
            "BankOfAmerica-10M-USD",
            "BANK-OF-AMERICA-N.A.-USD-20251020014143.json",
            "BANK-OF-AMERICA-10M",
        ),
    ]

    for name, filename, vault_id in transfer_files:
        try:
            with open(filename, "r") as f:
                data = json.load(f)
                transfers.append(
                    {
                        "name": name,
                        "file": filename,
                        "data": {
                            "amount": data["transferExecution"]["amount"],
                            "currency": data["transferExecution"]["currency"],
                            "beneficiary": data["beneficiaryDetails"],
                            "reference": data.get("swiftDetails", {}).get(
                                "field70", f"{name} T+0"
                            ),
                            "uetr": data["transferExecution"]["uetr"],
                            "toVaultId": vault_id,
                        },
                    }
                )
        except Exception as e:
            print(f"⚠️  Failed to load {name}: {e}")

    print(f"\n✅ Loaded {len(transfers)} transfers")

    # Execute all transfers
    results = []
    for transfer in transfers:
        success = execute_transfer_with_mtls(
            transfer["name"], transfer.get("data", None), cert_files
        )
        results.append((transfer["name"], success))
        time.sleep(2)  # Brief pause between transfers

    # Summary
    print(f"\n{'='*80}")
    print("📊 EXECUTION SUMMARY")
    print(f"{'='*80}")

    successful = sum(1 for _, success in results if success)
    failed = len(results) - successful

    print(f"\nTotal Transfers: {len(results)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")

    print("\nResults:")
    for name, success in results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"  {status}: {name}")


if __name__ == "__main__":
    main()

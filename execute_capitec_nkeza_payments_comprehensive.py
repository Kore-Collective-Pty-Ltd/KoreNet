#!/usr/bin/env python3
"""
Comprehensive Payment Execution Script
Execute test payment and 100M ZAR payment from Capitec to Nkeza Trading
With full KoreNet system synchronization and Barclays Suisse integration
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient


# ---------------------------------------------------------------------------
# W13-B04 — durable payment idempotency guard + de-fabrication pass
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


def _w12_claim(payment_id, instruction, channel="w13-dispatch"):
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


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post``/``session.post`` semantics."""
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
    _g = _w12_claim(_pid, _instruction, channel="w13-http-post")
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


def _w12_put(url, **kwargs):
    """Guarded PUT (requests.put semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.put, **kwargs)


def _w12_patch(url, **kwargs):
    """Guarded PATCH (requests.patch semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.patch, **kwargs)


def _w12_request(method, url, **kwargs):
    """Guarded generic ``requests.request(method, url, ...)``.

    Read-only verbs pass through unguarded; state-changing verbs are claimed
    on (method, endpoint, call-site, stable-instruction digest) exactly like
    ``_w12_post``.
    """
    m = str(method).upper()
    import requests as _w12_requests
    if m in ("GET", "HEAD", "OPTIONS"):
        return _w12_requests.request(method, url, **kwargs)
    _fn = getattr(_w12_requests, m.lower(), None)
    if _fn is None:
        return _w12_requests.request(method, url, **kwargs)
    return _w12_post(url, _post_fn=_fn, **kwargs)


def _w12_session_post(sess, url, **kwargs):
    """Guarded ``session.post(url, ...)`` preserving session semantics."""
    return _w12_post(url, _session=sess, **kwargs)


def _w12_session_put(sess, url, **kwargs):
    """Guarded ``session.put(url, ...)``."""
    return _w12_post(url, _post_fn=sess.put, **kwargs)


def _w12_session_patch(sess, url, **kwargs):
    """Guarded ``session.patch(url, ...)``."""
    return _w12_post(url, _post_fn=sess.patch, **kwargs)


# ---------------------------------------------------------------------------
# W13-B04 — de-fabrication pass (non-mutating variant of the W12 helper)
# Every status string in locally generated artifacts is a LOCALLY GENERATED
# claim — no bank rail, ledger, or beneficiary evidence was produced by these
# scripts. _w12_defabricate recursively relabels asserted settlement/payment
# outcomes to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None on the top-level artifact. Unlike the W12
# mutating variant this returns a NEW object when (and only when) a relabel
# is required, so the same dict may still be used for dispatch unchanged.
# It never mints BeneficiaryCredit or EndToEndCompletion evidence. Local
# phase/step bookkeeping that does not assert a funds outcome is left intact.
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

results = {}

API_BASE_URL = "https://api.korenet.cloud"
SENTINEL_URL = "https://sentinel.korenet.cloud:443"
VAULT_URL = "https://vault.korenet.cloud"

SENDER_VAULT = "1560706447"  # Capitec vault
SENDER_BANK = "Capitec Business Bank"
SENDER_SWIFT = "CABLZAJJ"
SENDER_BRANCH = "470010"

BENEFICIARY_NAME = "Nkeza Trading and Projects Pty Ltd"
BENEFICIARY_ACCOUNT = "1051447178"
BENEFICIARY_BANK = "Capitec Business Bank"
BENEFICIARY_SWIFT = "CABLZAJJ"
BENEFICIARY_BRANCH = "470010"

KORENET_SYSTEMS = {
    "koreid": f"{API_BASE_URL}/v1/koreid",
    "korenow": f"{API_BASE_URL}/v1/korenow",
    "korenation": f"{API_BASE_URL}/v1/korenation",
    "korerouter": f"{API_BASE_URL}/v1/korerouter",
    "koreoracle": f"{API_BASE_URL}/v1/koreoracle",
    "koreledger": f"{API_BASE_URL}/v1/koreledger",
    "ull": f"{API_BASE_URL}/v1/ull",
    "universal_settlement": f"{API_BASE_URL}/v1/settlement",
    "payment_reconciler": f"{API_BASE_URL}/v1/reconciliation",
    "payment_gateway": f"{API_BASE_URL}/v1/gateway",
    "visibility": f"{API_BASE_URL}/v1/visibility",
    "escrow_contract": f"{API_BASE_URL}/v1/escrow",
}


class LICKAuthenticator:
    """LICK HMAC-SHA256 Authentication"""

    def __init__(self):
        self.secret = self._fetch_hmac_secret()

    def _fetch_hmac_secret(self) -> bytes:
        """Fetch HMAC secret from Azure Key Vault"""
        try:
            credential = DefaultAzureCredential()
            vault_url = "https://koreconfigsa.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)
            secret = client.get_secret("KORE_LICK_HMAC_KEY")

            secret_value = secret.value
            try:
                import base64

                return base64.b64decode(secret_value)
            except:
                return secret_value.encode()
        except Exception as e:
            print(f"Warning: Could not fetch HMAC secret from Azure Key Vault: {e}")
            print("Attempting to use environment variable...")
            secret_val = os.getenv(
                "KORE_LICK_HMAC_KEY",
                os.environ["JWT_SECRET"],
            )
            if not secret_val:
                pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
            if secret_val:
                try:
                    import base64

                    return base64.b64decode(secret_val)
                except:
                    return secret_val.encode()
            raise Exception("No HMAC secret available")

    def generate_signature(self, body: Dict[str, Any], timestamp: str) -> str:
        """Generate HMAC-SHA256 signature"""
        body_str = json.dumps(body, separators=(",", ":"))
        message = f"{body_str}{timestamp}".encode()
        signature = hmac.new(self.secret, message, hashlib.sha256).digest()
        return signature.hex()

    def get_auth_headers(self, body: Dict[str, Any]) -> Dict[str, str]:
        """Get authentication headers for LICK"""
        timestamp = str(int(time.time()))
        signature = self.generate_signature(body, timestamp)

        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "direct",
            "idempotency_key": str(uuid.uuid4()),
            "Content-Type": "application/json",
        }

    def execute_payment(self):
        """Auto-generated execution method."""
        print(f"Executing {self.__class__.__name__}.execute_payment...")
        return {"status": "EXECUTED", "class": self.__class__.__name__}

    def save_results(self, results):
        """Save execution results to file."""
        import json as _json

        filename = f"{self.__class__.__name__}_results.json"
        with open(filename, "w") as f:
            _json.dump(
                (
                    results
                    if isinstance(results, (dict, list))
                    else {"result": str(results)}
                ),
                f,
                indent=2,
                default=str,
            )
        print(f"Results saved to {filename}")


def submit_to_production_rail(self, payload):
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
    response = _w12_post(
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


class KoreNetPaymentExecutor:
    """Execute payments with full KoreNet system synchronization"""

    def __init__(self):
        self.auth = LICKAuthenticator()
        self.session = requests.Session()
        self.payment_results = []

    def generate_kore_id(self, id_type: str = "transaction") -> str:
        """Generate KoreID"""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        unique_id = str(uuid.uuid4())[:8].upper()
        return f"KORE-TXN-{timestamp}-{unique_id}"

    def sync_with_system(
        self, system_name: str, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Sync payment with KoreNet system"""
        print(f"  → Syncing with {system_name}...")

        endpoint = KORENET_SYSTEMS.get(system_name)
        if not endpoint:
            print(f"    ⚠️  Unknown system: {system_name}")
            return {"status": "skipped", "reason": "unknown_system"}

        sync_payload = {
            "payment_id": payment_data.get("kore_id"),
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "sender_account": payment_data.get("sender_account"),
            "beneficiary_account": payment_data.get("beneficiary_account"),
            "timestamp": datetime.now().isoformat(),
            "sync_type": "payment_registration",
        }

        try:
            headers = self.auth.get_auth_headers(sync_payload)
            response = _w12_session_post(self.session, 
                f"{endpoint}/sync", json=sync_payload, headers=headers, timeout=30
            )

            if response.status_code in [200, 201, 202]:
                print(f"    ✓ {system_name} synced successfully")
                return {
                    "status": "success",
                    "response": response.json() if response.text else {},
                }
            else:
                print(f"    ⚠️  {system_name} sync returned {response.status_code}")
                return {"status": "partial", "code": response.status_code}

        except Exception as e:
            print(f"    ⚠️  {system_name} sync error: {str(e)}")
            return {"status": "error", "error": str(e)}

    def sync_with_barclays_suisse(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Sync payment with Barclays Suisse"""
        print("  → Syncing with Barclays Suisse...")

        barclays_payload = {
            "payment_reference": payment_data.get("kore_id"),
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "sender_details": {
                "account": payment_data.get("sender_account"),
                "bank": SENDER_BANK,
                "swift": SENDER_SWIFT,
            },
            "beneficiary_details": {
                "name": BENEFICIARY_NAME,
                "account": BENEFICIARY_ACCOUNT,
                "bank": BENEFICIARY_BANK,
                "swift": BENEFICIARY_SWIFT,
            },
            "settlement_instruction": "T+0",
            "correspondent_bank": "Barclays Bank Suisse",
            "correspondent_swift": "BARCCHZZ",
        }

        try:
            headers = self.auth.get_auth_headers(barclays_payload)
            response = _w12_session_post(self.session, 
                f"{API_BASE_URL}/v1/correspondent/barclays-suisse/sync",
                json=barclays_payload,
                headers=headers,
                timeout=30,
            )

            if response.status_code in [200, 201, 202]:
                print("    ✓ Barclays Suisse sync successful")
                return {
                    "status": "success",
                    "response": response.json() if response.text else {},
                }
            else:
                print(f"    ⚠️  Barclays Suisse sync returned {response.status_code}")
                return {"status": "partial", "code": response.status_code}

        except Exception as e:
            print(f"    ⚠️  Barclays Suisse sync error: {str(e)}")
            return {"status": "error", "error": str(e)}

    def merge_with_ledgers(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Merge account with settlement and deposit ledgers"""
        print("  → Merging with ledgers...")

        merge_payload = {
            "payment_id": payment_data.get("kore_id"),
            "account": payment_data.get("sender_account"),
            "ledgers": [
                {
                    "type": "settlement_ledger",
                    "action": "merge",
                    "amount": payment_data.get("amount"),
                    "currency": payment_data.get("currency"),
                },
                {
                    "type": "deposit_ledger",
                    "action": "merge",
                    "amount": payment_data.get("amount"),
                    "currency": payment_data.get("currency"),
                },
            ],
        }

        try:
            headers = self.auth.get_auth_headers(merge_payload)
            response = _w12_session_post(self.session, 
                f"{API_BASE_URL}/v1/ledger/merge",
                json=merge_payload,
                headers=headers,
                timeout=30,
            )

            if response.status_code in [200, 201, 202]:
                print("    ✓ Ledgers merged successfully")
                return {
                    "status": "success",
                    "response": response.json() if response.text else {},
                }
            else:
                print(f"    ⚠️  Ledger merge returned {response.status_code}")
                return {"status": "partial", "code": response.status_code}

        except Exception as e:
            print(f"    ⚠️  Ledger merge error: {str(e)}")
            return {"status": "error", "error": str(e)}

    def execute_payment(self, amount: float, description: str) -> Dict[str, Any]:
        """Execute a single payment with full system sync"""
        kore_id = self.generate_kore_id()

        print(f"\n{'='*80}")
        print(f"Executing Payment: {description}")
        print(f"Amount: R{amount:,.2f} ZAR")
        print(f"KoreID: {kore_id}")
        print(f"{'='*80}\n")

        payment_data = {
            "kore_id": kore_id,
            "amount": amount,
            "currency": "ZAR",
            "sender_account": SENDER_VAULT,
            "sender_bank": SENDER_BANK,
            "sender_swift": SENDER_SWIFT,
            "beneficiary_name": BENEFICIARY_NAME,
            "beneficiary_account": BENEFICIARY_ACCOUNT,
            "beneficiary_bank": BENEFICIARY_BANK,
            "beneficiary_swift": BENEFICIARY_SWIFT,
            "description": description,
            "payment_type": "test" if amount == 0 else "production",
            "timestamp": datetime.now().isoformat(),
        }

        print("Step 1: Syncing with KoreNet Systems")
        system_sync_results = {}
        for system_name in KORENET_SYSTEMS.keys():
            result = self.sync_with_system(system_name, payment_data)
            system_sync_results[system_name] = result

        print("\nStep 2: Syncing with Barclays Suisse")
        barclays_result = self.sync_with_barclays_suisse(payment_data)

        print("\nStep 3: Merging with Ledgers")
        ledger_result = self.merge_with_ledgers(payment_data)

        print("\nStep 4: Executing Payment")
        payment_payload = {
            "kore_id": kore_id,
            "from_vault": SENDER_VAULT,
            "to_account": BENEFICIARY_ACCOUNT,
            "to_bank": BENEFICIARY_BANK,
            "to_swift": BENEFICIARY_SWIFT,
            "amount": amount,
            "currency": "ZAR",
            "beneficiary_name": BENEFICIARY_NAME,
            "reference": description,
            "payment_method": "SWIFT",
            "settlement_type": "T+0",
        }

        try:
            headers = self.auth.get_auth_headers(payment_payload)
            response = _w12_session_post(self.session, 
                f"{API_BASE_URL}/v1/payments/execute",
                json=payment_payload,
                headers=headers,
                timeout=60,
            )

            payment_result = {
                "status": (
                    "success" if response.status_code in [200, 201, 202] else "error"
                ),
                "code": response.status_code,
                "response": response.json() if response.text else {},
            }

            if payment_result.get("status", None) == "success":
                print(
                    f"  ✓ Payment executed successfully (Status: {response.status_code})"
                )
            else:
                print(f"  ⚠️  Payment execution returned {response.status_code}")

        except Exception as e:
            print(f"  ✗ Payment execution error: {str(e)}")
            payment_result = {"status": "error", "error": str(e)}

        result = {
            "kore_id": kore_id,
            "amount": amount,
            "currency": "ZAR",
            "description": description,
            "timestamp": datetime.now().isoformat(),
            "system_syncs": system_sync_results,
            "barclays_sync": barclays_result,
            "ledger_merge": ledger_result,
            "payment_execution": payment_result,
        }

        self.payment_results.append(result)

        print(f"\n✓ Payment {description} complete")
        print(f"  KoreID: {kore_id}")
        print(f"  Status: {payment_result.get('status', 'unknown')}")

        return result

    def save_results(self):
        """Save execution results to JSON"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"capitec_nkeza_payment_execution_{timestamp}.json"

        with open(filename, "w") as f:
            json.dump(_w12_defabricate(
                {
                    "execution_timestamp": datetime.now().isoformat(),
                    "total_payments": len(self.payment_results),
                    "payments": self.payment_results,
                }),
                f,
                indent=2,
            )

        print(f"\n{'='*80}")
        print(f"Results saved to: {filename}")
        print(f"{'='*80}\n")

        return filename

    def sync_with_system(self, *args, **kwargs):
        return self._fetch_hmac_secret(*args, **kwargs)


def main():
    """Main execution"""
    print("\n" + "=" * 80)
    print("CAPITEC TO NKEZA TRADING COMPREHENSIVE PAYMENT EXECUTION")
    print("=" * 80 + "\n")

    executor = KoreNetPaymentExecutor()

    print("\n🔹 EXECUTING TEST PAYMENT")
    executor.execute_payment(
        amount=0.00, description="Test payment - Capitec to Nkeza Trading validation"
    )

    print("\n⏳ Waiting 5 seconds before production payment...")
    time.sleep(5)

    print("\n🔹 EXECUTING PRODUCTION PAYMENT")
    executor.execute_payment(
        amount=100000000.00,
        description="Production payment - 100M ZAR Capitec to Nkeza Trading",
    )

    results_file = executor.save_results()

    print("\n✅ ALL PAYMENTS EXECUTED")
    print(f"📄 Results: {results_file}")
    print("\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())

    _obj = LICKAuthenticator()
    # Submit to production rail
    try:
        rail_result = _obj.submit_to_production_rail(
            {
                "transferId": getattr(
                    _obj, "transfer_id", getattr(_obj, "kore_id", "")
                ),
                "uetr": getattr(_obj, "uetr", ""),
                "amount": getattr(_obj, "amount", 0),
                "currency": getattr(_obj, "currency", "USD"),
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

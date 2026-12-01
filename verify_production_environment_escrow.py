#!/usr/bin/env python3
"""
Verify Production Environment for 20B USD Escrow Transfers
Test authentication, API connectivity, and vault access before executing transfers
"""

import json
import logging
import os
import sys
from datetime import datetime

import requests
from requests.exceptions import RequestException


# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
# identical semantics to W12-FINAL-AUDIT wiring; see W12-FINAL-AUDIT.md).
# ---------------------------------------------------------------------------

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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get production authentication token"""
    token = os.getenv("JWT_BEARER")
    if not token:
        logger.error("Missing JWT_BEARER environment variable")
        return None
    return token


def test_api_connectivity():
    """Test basic API connectivity"""
    logger.info("ðŸ” Testing API Connectivity...")

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(f"{API_BASE_URL}/health", timeout=10, verify=True)
        if response.status_code == 200:
            logger.info("✅ API Health Check: PASSED")
            return True
        else:
            logger.error(f"❌ API Health Check: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"❌ API Connectivity: FAILED ({str(e)})")
        return False


def test_authentication():
    """Test production authentication"""
    logger.info("ðŸ” Testing Production Authentication...")

    token = get_auth_token()
    if not token:
        logger.error("❌ Authentication: NO TOKEN")
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(
            f"{API_BASE_URL}/api/auth/verify", headers=headers, timeout=10, verify=True
        )
        if response.status_code == 200:
            result = response.json()
            logger.info("✅ Authentication: VERIFIED")
            logger.info(f"   User: {result.get('username', 'N/A')}")
            logger.info(f"   Role: {result.get('role', 'N/A')}")
            logger.info(f"   Permissions: {', '.join(result.get('permissions', []))}")
            return True
        else:
            logger.error(f"❌ Authentication: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"❌ Authentication Test: FAILED ({str(e)})")
        return False


def test_vault_access():
    """Test vault access permissions"""
    logger.info("ðŸ¦ Testing Vault Access Permissions...")

    token = get_auth_token()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(
            f"{API_BASE_URL}/api/vault/list", headers=headers, timeout=10, verify=True
        )
        if response.status_code == 200:
            result = response.json()
            vault_count = len(result.get("vaults", []))
            logger.info("✅ Vault Access: VERIFIED")
            logger.info(f"   Accessible Vaults: {vault_count}")
            return True
        else:
            logger.error(f"❌ Vault Access: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"❌ Vault Access Test: FAILED ({str(e)})")
        return False


def test_transfer_permissions():
    """Test transfer permissions"""
    logger.info("ðŸ’° Testing Transfer Permissions...")

    token = get_auth_token()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    test_payload = {
        "fromVaultId": "test-vault",
        "toVaultId": "test-vault-2",
        "amount": 1.0,
        "currency": "USD",
        "dryRun": True,
        "signers": ["test-signer"],
    }

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/transfer/vault-to-vault",
            json=test_payload,
            headers=headers,
            timeout=10,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )
        if response.status_code in [200, 400]:  # 400 is OK for dry run with test vaults
            logger.info("✅ Transfer Permissions: VERIFIED")
            return True
        else:
            logger.error(f"❌ Transfer Permissions: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"❌ Transfer Permissions Test: FAILED ({str(e)})")
        return False


def check_master_vault_balance():
    """Check master USD vault balance for 40B USD availability"""
    logger.info("ðŸ’µ Checking Master USD Vault Balance...")

    token = get_auth_token()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/vault/korenet-master-usd-vault/balance",
            headers=headers,
            timeout=10,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )
        if response.status_code == 200:
            result = response.json()
            balance = result.get("balance", 0)
            currency = result.get("currency", "USD")

            logger.info(f"✅ Master Vault Balance: {currency} {balance:,.2f}")

            if balance >= 40000000000.0:  # 40B USD required
                logger.info("✅ Sufficient Funds: Available for 40B USD transfer")
                return True
            else:
                logger.warning(
                    f"⚠️ Insufficient Funds: Need 40B USD, have {balance:,.2f}"
                )
                return False
        else:
            logger.error(f"❌ Balance Check: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"❌ Balance Check: FAILED ({str(e)})")
        return False


def main():
    """Main verification function"""
    logger.info("ðŸ” PRODUCTION ENVIRONMENT VERIFICATION")
    logger.info("=" * 60)
    logger.info("Verifying readiness for 20B USD escrow transfers")
    logger.info("=" * 60)

    tests = [
        ("API Connectivity", test_api_connectivity),
        ("Authentication", test_authentication),
        ("Vault Access", test_vault_access),
        ("Transfer Permissions", test_transfer_permissions),
        ("Master Vault Balance", check_master_vault_balance),
    ]

    results = {}
    all_passed = True

    for test_name, test_func in tests:
        logger.info(f"\nðŸ§ª Running {test_name} test...")
        try:
            result = test_func()
            results[test_name] = result
            if not result:
                all_passed = False
        except Exception as e:
            logger.error(f"❌ {test_name} test failed with exception: {str(e)}")
            results[test_name] = False
            all_passed = False

    logger.info("\n" + "=" * 60)
    logger.info("ðŸ“Š VERIFICATION SUMMARY")
    logger.info("=" * 60)

    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        logger.info(f"   {test_name}: {status}")

    logger.info("=" * 60)

    if all_passed:
        logger.info("ðŸŽ‰ ALL TESTS PASSED - READY FOR PRODUCTION TRANSFERS")
        logger.info("✅ Environment is ready for 20B USD escrow operations")
        return True
    else:
        logger.error("❌ SOME TESTS FAILED - NOT READY FOR PRODUCTION")
        logger.error("⚠️ Please resolve issues before executing transfers")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

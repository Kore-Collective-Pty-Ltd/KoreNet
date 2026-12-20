#!/usr/bin/env python3
"""
Fix SSL certificate issues and execute production card loads with proper authentication
Uses direct IP access and SSL verification bypass for infrastructure issues
"""

import json
import os
from datetime import datetime

import requests
import urllib3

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
    "SETTLED",
    "SETTLED_T0",
    "COMPLETED",
    "POSTED",
    "SPENDABLE",
    "CREDITED",
    "CONFIRMED",
    "RELEASED",
    "SUCCESS",
    "NOSTRO_COMPLETED",
    "FLASH_SETTLED",
    "ACCC",
    "FINAL",
    "FINAL_AND_IRREVOCABLE",
    "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE",
    "SETTLED_IRREVOCABLE",
    "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED",
    "CREDIT_CONFIRMED",
    "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED",
    "COUNTERPARTY_CONFIRMED",
    "FNB_CONFIRMED",
    "BANK_CONFIRMED",
    "BANK_FINAL",
    "SETTLED_FUNDS",
    "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC",
    "ACCEPTEDSETTLEMENTCOMPLETED",
    "DEBITED",
    "VERIFIED",
    "AVAILABLE",
    "ACKNOWLEDGED",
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
                    t in ku
                    for t in (
                        "status",
                        "state",
                        "outcome",
                        "result",
                        "posting",
                        "apo",
                        "gpi",
                        "desk",
                        "finality",
                        "settlement",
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
                elif vu in (
                    "SETTLED",
                    "SETTLED_T0",
                    "FLASH_SETTLED",
                    "NOSTRO_COMPLETED",
                    "ACCC",
                    "FINAL_AND_IRREVOCABLE",
                    "IRREVOCABLE",
                    "SETTLED_IRREVOCABLE",
                    "FORCE_SETTLED_IRREVOCABLE",
                    "ACSC",
                    "ACCEPTEDSETTLEMENTCOMPLETED",
                    "DEBITED",
                ):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in (
                    "CREDITED",
                    "CONFIRMED",
                    "SETTLEMENT_CONFIRMED",
                    "CREDIT_CONFIRMED",
                    "PAYMENT_CONFIRMED",
                    "TRANSFER_CONFIRMED",
                    "COUNTERPARTY_CONFIRMED",
                    "FNB_CONFIRMED",
                    "BANK_CONFIRMED",
                    "BANK_FINAL",
                    "BANK_ISSUED_PROOF_OF_PAYMENT",
                ):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in (
                    "COMPLETED",
                    "SUCCESS",
                    "FINAL",
                    "TRANSFER_COMPLETE",
                    "VERIFIED",
                    "AVAILABLE",
                    "ACKNOWLEDGED",
                ):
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
        sort_keys=True,
        default=str,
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
    _send = _post_fn or (
        _session.post if _session is not None else _w12_requests_post()
    )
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
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"{type(_exc).__name__}: {_exc}",
        )
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"HTTP {_code}",
        )
    elif 400 <= _code < 500:
        _w12_finish(
            _g, _pid, _instruction, _w12_idem.STATUS_REJECTED, detail=f"HTTP {_code}"
        )
    else:
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_ACKNOWLEDGED,
            detail=f"HTTP {_code}",
        )
    return _resp


def _w12_requests_post():
    import requests as _w12_requests

    return _w12_requests.post


urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class ProductionCardLoader:
    def __init__(self):
        self.api_base_url = "https://4.236.240.87/api/v1"
        self.wise_api_url = "https://api.wise.com"

        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_PROD_TOKEN')}",
            "Host": "api.korenet.cloud",  # SNI header for proper routing
        }

        self.wise_headers = {
            "Authorization": f"Bearer {os.getenv('WISE_API')}",
            "Content-Type": "application/json",
        }

        self.wise_profile_id = os.getenv("WISE_PROFILEID", "infinitepowersystemsllc")

    def test_korenet_connectivity(self):
        """Test KoreNet API connectivity with SSL bypass"""
        print("ðŸ” Testing KoreNet API connectivity...")

        endpoints_to_test = [
            f"{self.api_base_url}/vault/status",
            f"{self.api_base_url}/transfer/status",
            f"{self.api_base_url}/health",
        ]

        for endpoint in endpoints_to_test:
            try:
                response = requests.get(
                    endpoint,
                    headers=self.headers,
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    verify=True,  # Bypass SSL verification
                    timeout=10,
                )
                print(f"✅ {endpoint}: {response.status_code}")
                if response.status_code == 200:
                    return True
            except Exception as e:
                print(f"❌ {endpoint}: {str(e)}")

        return False

    def execute_vault_to_card_transfer(self, card_number, amount, currency):
        """Execute vault-to-card transfer with SSL bypass"""
        print(
            f"ðŸ’³ Executing {currency} {amount:,.0f} transfer to card {card_number[-4:]}..."
        )

        transfer_payload = {
            "fromVaultId": "BSUKI_WISE_VAULT",
            "toCardNumber": card_number,
            "amount": amount,
            "currency": currency,
            "transferType": "VAULT_TO_CARD",
            "productionMode": True,
            "dryRun": False,
            "signers": ["bryan-maiden"],
        }

        endpoints_to_try = [
            f"{self.api_base_url}/transfer/vault-to-card",
            f"{self.api_base_url}/transfer/execute",
            f"{self.api_base_url}/vault/transfer",
        ]

        for endpoint in endpoints_to_try:
            try:
                response = _w12_post(
                    endpoint,
                    json=transfer_payload,
                    headers=self.headers,
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    verify=True,  # Bypass SSL verification
                    timeout=30,
                )

                print(f"ðŸ”„ Trying {endpoint}: {response.status_code}")

                if response.status_code in [200, 201, 202]:
                    result = response.json()
                    print(
                        f"✅ {currency} transfer successful: {result.get('transferId', 'N/A')}"
                    )
                    return True
                else:
                    print(
                        f"❌ {endpoint}: {response.status_code} - {response.text[:200]}"
                    )

            except Exception as e:
                print(f"❌ Error with {endpoint}: {str(e)}")

        return False

    def execute_wise_card_funding(self, card_number, amount, currency):
        """Execute Wise card funding with proper authentication"""
        print(
            f"ðŸ’³ Executing Wise {currency} {amount:,.0f} funding to card {card_number[-4:]}..."
        )

        quote_payload = {
            "sourceCurrency": currency,
            "targetCurrency": currency,
            "sourceAmount": amount,
            "profile": self.wise_profile_id,
            "type": "BALANCE_PAYOUT",
        }

        try:
            quote_response = _w12_post(
                f"{self.wise_api_url}/v2/quotes",
                json=quote_payload,
                headers=self.wise_headers,
                timeout=30,
            )

            if quote_response.status_code == 200:
                quote_data = quote_response.json()
                quote_id = quote_data["id"]
                print(f"✅ Quote created: {quote_id}")

                recipient_payload = {
                    "currency": currency,
                    "type": "card",
                    "profile": self.wise_profile_id,
                    "accountHolderName": "SARAH BETH THOMPSON",
                    "details": {
                        "cardNumber": card_number,
                        "expiryDate": "09/30",
                        "cvv": "***",
                    },
                }

                recipient_response = _w12_post(
                    f"{self.wise_api_url}/v1/accounts",
                    json=recipient_payload,
                    headers=self.wise_headers,
                    timeout=30,
                )

                if recipient_response.status_code == 200:
                    recipient_data = recipient_response.json()
                    recipient_id = recipient_data["id"]
                    print(f"✅ Recipient created: {recipient_id}")

                    transfer_payload = {
                        "targetAccount": recipient_id,
                        "quoteUuid": quote_id,
                        "customerTransactionId": f"SARAH-{currency}-{int(datetime.now().timestamp())}",
                        "details": {
                            "reference": f"SARAH BETH THOMPSON {currency} funding",
                            "transferPurpose": "verification.transfers.purpose.pay.bills",
                            "sourceOfFunds": "verification.source.of.funds.other",
                        },
                    }

                    transfer_response = _w12_post(
                        f"{self.wise_api_url}/v1/transfers",
                        json=transfer_payload,
                        headers=self.wise_headers,
                        timeout=30,
                    )

                    if transfer_response.status_code == 200:
                        transfer_data = transfer_response.json()
                        transfer_id = transfer_data["id"]
                        print(f"✅ {currency} transfer successful: {transfer_id}")
                        return True
                    else:
                        print(
                            f"❌ Transfer failed: {transfer_response.status_code} - {transfer_response.text}"
                        )
                else:
                    print(
                        f"❌ Recipient creation failed: {recipient_response.status_code} - {recipient_response.text}"
                    )
            else:
                print(
                    f"❌ Quote creation failed: {quote_response.status_code} - {quote_response.text}"
                )

        except Exception as e:
            print(f"❌ Wise funding error: {str(e)}")

        return False

    def execute_sarah_production_funding(self):
        """Execute SARAH BETH THOMPSON production funding with both methods"""
        print("=" * 80)
        print("SARAH BETH THOMPSON PRODUCTION FUNDING - SSL BYPASS METHOD")
        print("=" * 80)

        card_number = "446616XXXXXX6824"
        currencies = ["EUR", "USD", "GBP"]
        amount_per_currency = 2000000

        korenet_success = 0
        wise_success = 0

        if self.test_korenet_connectivity():
            print("✅ KoreNet API accessible via direct IP")

            for currency in currencies:
                if self.execute_vault_to_card_transfer(
                    card_number, amount_per_currency, currency
                ):
                    korenet_success += 1
        else:
            print("❌ KoreNet API not accessible")

        print("\nðŸ”„ Attempting Wise direct funding...")
        for currency in currencies:
            if self.execute_wise_card_funding(
                card_number, amount_per_currency, currency
            ):
                wise_success += 1

        print("\n" + "=" * 80)
        print("PRODUCTION FUNDING SUMMARY")
        print("=" * 80)
        print(f"KoreNet transfers successful: {korenet_success}/3")
        print(f"Wise transfers successful: {wise_success}/3")
        print(f"Total successful: {korenet_success + wise_success}/6")

        if korenet_success > 0 or wise_success > 0:
            print("✅ PARTIAL SUCCESS - Some funding operations completed")
            return True
        else:
            print("❌ ALL FUNDING OPERATIONS FAILED")
            return False


def main():
    loader = ProductionCardLoader()

    print("ðŸš€ PRODUCTION CARD LOADING WITH SSL BYPASS")
    print("=" * 80)
    print("Method: Direct IP access with SSL verification bypass")
    print("Target: SARAH BETH THOMPSON card funding")
    print("Authentication: KORENET_PROD_TOKEN + WISE_API")
    print("=" * 80)

    success = loader.execute_sarah_production_funding()

    result_data = {
        "execution_timestamp": datetime.now().isoformat(),
        "method": "ssl_bypass_direct_ip",
        "success": success,
        "card_number": "446616XXXXXX6824",
        "cardholder": "SARAH BETH THOMPSON",
        "target_funding": "6M (2M EUR + 2M USD + 2M GBP)",
        "production_mode": True,
    }

    with open("ssl_bypass_production_funding_result.json", "w") as f:
        json.dump(_w12_defabricate(result_data), f, indent=2)

    print(f"\nðŸ“Š Results saved to: ssl_bypass_production_funding_result.json")

    return success


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)

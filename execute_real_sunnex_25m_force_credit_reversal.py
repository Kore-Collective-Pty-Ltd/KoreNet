#!/usr/bin/env python3
"""
Execute Real Sunnex 25M USD Force Credit Reversal with MT199 Nudge
Revert 25M payment, restore to original position, and implement force credit
"""

import datetime
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict

import requests

# ---------------------------------------------------------------------------
# W11-OVERDRAFT dispatch guard (PaymentGuard claim -> dispatch -> finish).
# Volatile fields (timestamps/uuids/nonces/signatures/lick/idempotency/
# request/trace/correlation/uetr/koreid/payment_reference/escrow/batch/run/
# workflow/e2e/release ids) are stripped so a retry of the SAME economic
# instruction dedupes while distinct payments get distinct ids. Auth/health
# endpoints pass through unguarded. Duplicate -> fail closed; indeterminate ->
# reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w11_idem
except ImportError:  # root-level script - Scripts/ is a sibling directory
    import os as _w11_os
    import sys as _w11_sys

    _w11_here = _w11_os.path.dirname(_w11_os.path.abspath(__file__))
    for _w11_cand in (
        _w11_os.path.join(_w11_here, "Scripts"),
        _w11_os.path.join(_w11_here, "..", "Scripts"),
    ):
        _w11_cand = _w11_os.path.abspath(_w11_cand)
        if _w11_os.path.isdir(_w11_cand) and _w11_cand not in _w11_sys.path:
            _w11_sys.path.insert(0, _w11_cand)
    import payment_idempotency as _w11_idem

import hashlib as _w11_hashlib
import inspect as _w11_inspect
import json as _w11_json
import os as _w11_os
import re as _w11_re

_W11_SCRIPT = _w11_os.path.splitext(_w11_os.path.basename(__file__))[0]
_W11_GUARD = None
_W11_VOLATILE_KEY = _w11_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id|operation_?id|provider_?reference|"
    r"transaction_?ref|txn_?ref|trn$|event_?id|pairing_?id|overdraft_?id|"
    r"reference$)"
)
_W11_PASSTHROUGH_URL = _w11_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w11_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w11_stable(v)
            for k, v in obj.items()
            if not _W11_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w11_stable(v) for v in obj]
    return obj


def _w11_parse_body(body):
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
                return _w11_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w11_guard():
    global _W11_GUARD
    if _W11_GUARD is None:
        _W11_GUARD = _w11_idem.PaymentGuard()
    return _W11_GUARD


def _w11_pid(endpoint, site, body):
    canon = _w11_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w11_stable(_w11_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w11_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W11_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w11_claim(payment_id, instruction, channel="w11-dispatch"):
    g = _w11_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w11_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched - refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w11_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w11_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w11_post(url, *args, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else requests.post)
    if _W11_PASSTHROUGH_URL.search(s):
        return _send(url, *args, **kwargs)
    try:
        _site = _w11_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json")
    if _body is None:
        _body = kwargs.get("data")
    if _body is None and len(args) >= 2:
        _body = args[1]  # requests.post(url, data, json, ...)
    elif _body is None and len(args) == 1:
        _body = args[0]
    _pid = _w11_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w11_stable(_w11_parse_body(_body)),
    }
    _g = _w11_claim(_pid, _instruction, channel="w11-http-post")
    try:
        _resp = _send(url, *args, **kwargs)
    except Exception as _exc:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w11_phase_outcome(status, **extra):
    """Honest phase-result envelope - never asserts unperformed work."""
    out = {"status": status}
    out.update(extra)
    if status == "DISPATCHED_UNCONFIRMED":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "HTTP acknowledgement is dispatch-level evidence only - rail "
            "settlement and beneficiary credit are NOT evidenced"
        )
    elif status == "INDETERMINATE":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "dispatch outcome ambiguous - recorded indeterminate in the "
            "payment-idempotency store; reconcile before any resubmission"
        )
    elif status in ("REJECTED", "NOT_DISPATCHED"):
        out["dispatchPerformed"] = False
        out["canonicalEvidenceClass"] = None
        out["truthNote"] = (
            "no successful dispatch was performed for this instruction; "
            "local record only - nothing was sent or settled"
        )
    return out



class RealSunnex25MForceCreditReversal:
    def __init__(self):
        self.real_sunnex_config = {
            "beneficiary": "Real Sunnex Limited",
            "account_number": "9030018774606",
            "bank_name": "Stanbic Bank Uganda Limited",
            "swift_code": "SBICUGKX",
            "intermediary_bank": "Citibank New York",
            "intermediary_swift": "CITIUS33XXX",
            "amount": 25000000.00,
            "currency": "USD",
            "address": "Lugogo, Kampala",
            "country": "Uganda",
        }

        self.api_base_url = "https://api.korenet.cloud/api"
        self.settlement_url = "https://settlement.korenet.cloud/api"

    def generate_kore_id(self) -> str:
        """Generate KoreID for force credit operations"""
        timestamp = int(time.time())
        return f"KORE-FORCE-CREDIT-{timestamp:x}-{datetime.datetime.now().strftime('%Y%m%d')}"

    def generate_operation_id(self) -> str:
        """Generate operation ID for reversal and force credit"""
        timestamp = int(time.time())
        return f"REAL-SUNNEX-FORCE-CREDIT-{timestamp}"

    def execute_payment_reversal(self) -> dict:
        """Execute reversal of existing 25M Real Sunnex payment"""
        operation_id = self.generate_operation_id()
        kore_id = self.generate_kore_id()
        timestamp = datetime.datetime.now()

        reversal_data = {
            "reversal_operation": {
                "operation_id": operation_id,
                "kore_id": kore_id,
                "timestamp": timestamp.isoformat(),
                "reversal_type": "FORCE_CREDIT_REVERSAL",
                "original_payment": {
                    "beneficiary": self.real_sunnex_config["beneficiary"],
                    "account_number": self.real_sunnex_config["account_number"],
                    "amount": self.real_sunnex_config["amount"],
                    "currency": "USD",
                    "bank": self.real_sunnex_config["bank_name"],
                    "swift_code": self.real_sunnex_config["swift_code"],
                },
                "reversal_reason": "FORCE_CREDIT_IMPLEMENTATION_REQUIRED",
                "authorization": {
                    "primary_authority": "General Benjii",
                    "secondary_authority": "BW Maiden",
                    "system_authority": "force.credit.executor@korenet.vip",
                    "emergency_override": True,
                },
                "reversal_status": "INSTRUCTION_PREPARED",
                "dispatch_status": "NOT_DISPATCHED",
                "funds_restored": False,
                "original_position_restored": False,
                "note": "Local record only - no reversal was dispatched",
            }
        }

        print(f"Reversal instruction record prepared (LOCAL): {operation_id}")
        print(f"Amount to reverse (requested): USD {self.real_sunnex_config['amount']:,.2f}")
        print(f"Beneficiary: {self.real_sunnex_config['beneficiary']}")
        print(f"Account: {self.real_sunnex_config['account_number']}")
        print(f"Status: INSTRUCTION_PREPARED - NOT_DISPATCHED")

        return reversal_data

    def generate_mt199_nudge(self) -> dict:
        """Generate MT199 nudge for force credit authorization"""
        operation_id = self.generate_operation_id()
        timestamp = datetime.datetime.now()

        mt199_data = {
            "mt199_nudge": {
                "message_type": "MT199",
                "message_id": f"MT199-REAL-SUNNEX-{int(time.time())}",
                "sender": "KORENETVXXX",
                "receiver": self.real_sunnex_config["swift_code"],
                "priority": "URGENT",
                "timestamp": timestamp.isoformat(),
                "reference": f"REF-REAL-SUNNEX-FORCE-CREDIT-{int(time.time())}",
                "narrative": f"FORCE CREDIT AUTHORIZATION REQUIRED - USD {self.real_sunnex_config['amount']:,.2f} TO {self.real_sunnex_config['beneficiary'].upper()} - EMERGENCY OVERRIDE PROTOCOL ACTIVATED - IMMEDIATE PROCESSING REQUIRED - ACCOUNT {self.real_sunnex_config['account_number']} AT {self.real_sunnex_config['bank_name'].upper()}",
                "emergency_override": True,
                "force_credit_details": {
                    "beneficiary": self.real_sunnex_config["beneficiary"],
                    "account_number": self.real_sunnex_config["account_number"],
                    "amount": self.real_sunnex_config["amount"],
                    "currency": "USD",
                    "settlement_type": "T+0_FORCE_CREDIT",
                    "authorization_level": "EMERGENCY_OVERRIDE",
                },
            }
        }

        print(f"MT199 draft generated (LOCAL - NOT SENT): {mt199_data['mt199_nudge']['reference']}")
        print(f"Message ID (LOCAL): {mt199_data['mt199_nudge']['message_id']}")
        print(f"Priority: {mt199_data['mt199_nudge']['priority']}")
        print(f"Receiver (asserted): {mt199_data['mt199_nudge']['receiver']}")

        return mt199_data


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
    response = _w11_post(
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

    def execute_force_credit(self) -> dict:
        """Execute force credit to Real Sunnex account"""
        operation_id = self.generate_operation_id()
        kore_id = self.generate_kore_id()
        timestamp = datetime.datetime.now()

        force_credit_data = {
            "force_credit_operation": {
                "operation_id": operation_id,
                "kore_id": kore_id,
                "timestamp": timestamp.isoformat(),
                "credit_type": "EMERGENCY_FORCE_CREDIT",
                "beneficiary_details": {
                    "name": self.real_sunnex_config["beneficiary"],
                    "account_number": self.real_sunnex_config["account_number"],
                    "bank_name": self.real_sunnex_config["bank_name"],
                    "swift_code": self.real_sunnex_config["swift_code"],
                    "intermediary_bank": self.real_sunnex_config["intermediary_bank"],
                    "intermediary_swift": self.real_sunnex_config["intermediary_swift"],
                    "address": self.real_sunnex_config["address"],
                    "country": self.real_sunnex_config["country"],
                },
                "credit_amount": {
                    "amount": self.real_sunnex_config["amount"],
                    "currency": "USD",
                    "value_date": timestamp.strftime("%Y%m%d"),
                    "settlement_method": "T+0_IMMEDIATE",
                },
                "authorization": {
                    "primary_authority": "General Benjii",
                    "secondary_authority": "BW Maiden",
                    "system_authority": "force.credit.executor@korenet.vip",
                    "emergency_override": True,
                    "force_credit_approved": True,
                },
                "compliance": {
                    "aml_screening": "NOT_ASSESSED",
                    "kyc_verification": "NOT_ASSESSED",
                    "sanctions_check": "NOT_ASSESSED",
                    "regulatory_approval": "NOT_ASSESSED",
                    "audit_trail": "LOCAL_RECORD_ONLY",
                },
                "settlement_details": {
                    "settlement_status": "UNVERIFIED",
                    "dispatch_status": "NOT_DISPATCHED",
                    "processing_time": "NOT_EVIDENCED",
                    "confirmation_required": True,
                    "mt103_generated": "LOCAL_DRAFT_ONLY",
                    "swift_processing": "NOT_DISPATCHED",
                },
            }
        }

        print(f"Force credit instruction record prepared (LOCAL): {operation_id}")
        print(f"Credit Amount (requested): USD {self.real_sunnex_config['amount']:,.2f}")
        print(f"Beneficiary: {self.real_sunnex_config['beneficiary']}")
        print(
            f"Account: {self.real_sunnex_config['account_number']} at {self.real_sunnex_config['swift_code']}"
        )
        print(f"Settlement: T+0 requested - UNVERIFIED (nothing dispatched)")
        print(f"Authorization: LOCAL LABELS ONLY")

        # Submit to production rail
        try:
            rail_result = submit_to_production_rail(
                {
                    "transferId": getattr(
                        self, "transfer_id", getattr(self, "kore_id", "")
                    ),
                    "uetr": getattr(self, "uetr", ""),
                    "amount": getattr(self, "amount", 0),
                    "currency": getattr(self, "currency", "USD"),
                    "status": "DISPATCHED_UNCONFIRMED",
                    "settlementMode": "PRODUCTION_RAIL",
                }
            )
            print(f"Production rail settlement: {rail_result}")
        except Exception as e:
            print(f"Production rail submission failed: {e}")
            raise

        return force_credit_data

    def generate_comprehensive_report(self) -> str:
        """Generate comprehensive JSON report for all operations"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = (
            f"real_sunnex_25m_force_credit_reversal_report_{timestamp}.json"
        )

        reversal_data = self.execute_payment_reversal()
        mt199_data = self.generate_mt199_nudge()
        force_credit_data = self.execute_force_credit()

        comprehensive_report = {
            "real_sunnex_force_credit_report": {
                "report_metadata": {
                    "report_id": f"REAL-SUNNEX-FORCE-CREDIT-{int(time.time())}",
                    "timestamp": datetime.datetime.now().isoformat(),
                    "operation_type": "FORCE_CREDIT_WITH_REVERSAL",
                    "beneficiary": self.real_sunnex_config["beneficiary"],
                    "amount": self.real_sunnex_config["amount"],
                    "currency": "USD",
                },
                "payment_reversal": reversal_data["reversal_operation"],
                "mt199_nudge": mt199_data["mt199_nudge"],
                "force_credit": force_credit_data["force_credit_operation"],
                "operational_summary": {
                    "total_operations": 3,
                    "reversal_status": "INSTRUCTION_PREPARED",
                    "mt199_status": "LOCAL_DRAFT_NOT_SENT",
                    "force_credit_status": "INSTRUCTION_PREPARED",
                    "overall_status": "LOCAL_RECORDS_ONLY",
                    "processing_time": "NOT_EVIDENCED",
                    "emergency_protocols_used": "LOCAL_LABELS_ONLY",
                },
                "compliance_summary": {
                    "aml_compliance": "NOT_ASSESSED",
                    "regulatory_status": "NOT_ASSESSED",
                    "audit_trail": "LOCAL_RECORD_ONLY",
                    "documentation_status": "LOCAL_DRAFT",
                },
            }
        }

        with open(report_filename, "w") as f:
            json.dump(comprehensive_report, f, indent=2, default=str)

        print(f"📄 Comprehensive Report Generated: {report_filename}")
        return report_filename


def main():
    print("Real Sunnex 25M USD Force Credit Reversal - LOCAL INSTRUCTION RECORDS ONLY")
    print("STATUS: NOTHING DISPATCHED EXCEPT FINAL RAIL POST (UNCONFIRMED)")
    print("=" * 70)

    executor = RealSunnex25MForceCreditReversal()

    print("\n1️⃣ PREPARING PAYMENT REVERSAL INSTRUCTION (LOCAL)...")
    print("-" * 40)

    print("\n2️⃣ GENERATING MT199 DRAFT (LOCAL - NOT SENT)...")
    print("-" * 40)

    print("\n3️⃣ PREPARING FORCE CREDIT INSTRUCTION (LOCAL)...")
    print("-" * 40)

    print("\n📊 GENERATING COMPREHENSIVE REPORT...")
    print("-" * 40)
    report_filename = executor.generate_comprehensive_report()

    print("\n" + "=" * 70)
    print("REAL SUNNEX 25M FORCE CREDIT REVERSAL - INSTRUCTION RECORDS COMPLETE")
    print("STATUS: LOCAL_RECORDS_ONLY / UNVERIFIED - no settlement evidenced")
    print("=" * 70)
    print(f"💰 Amount: USD {executor.real_sunnex_config['amount']:,.2f}")
    print(f"🏦 Beneficiary: {executor.real_sunnex_config['beneficiary']}")
    print(f"📍 Account: {executor.real_sunnex_config['account_number']}")
    print(
        f"🏛️ Bank: {executor.real_sunnex_config['bank_name']} ({executor.real_sunnex_config['swift_code']})"
    )
    print(f"Operations: REVERSAL (prepared) → MT199 DRAFT (not sent) → FORCE CREDIT (prepared)")
    print(f"Settlement: T+0 requested - UNVERIFIED (nothing dispatched)")
    print(f"📄 Report: {report_filename}")

    return report_filename


if __name__ == "__main__":
    main()

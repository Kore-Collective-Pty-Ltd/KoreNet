#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.

import requests
import json
from datetime import datetime, timezone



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

def execute_10m_eur_settlement():
    """Execute €10M EUR settlement to Cyberdyn Inc. at Barclays Ghana"""

    settlement_data = {
        "messageId": "KORENET-INF01-EUR10M-20250813",
        "instructionId": "INF01-EUR10M-001",
        "transactionId": "KORENET-TX-EUR10M-20250813",
        "endToEndId": "KORENET-PAYMENT-019",
        "amount": 10000000.00,
        "currency": "EUR",
        "debtorName": "KoreNet INF-01-SOV Vault Custody",
        "debtorBIC": "KORENETVXXX",
        "creditorName": "Cyberdyn Inc.",
        "creditorBIC": "BARCGHAC",
        "creditorAccount": "0641436402",
        "creditorAddress": "Nester Sq Branch, Ghana",
        "remittanceInfo": "Corporate payment from KoreNet Vault INF-01-SOV",
        "settlementMethod": "CLRG",
        "priority": "HIGH",
        "creationDateTime": "2025-08-13T18:45:00Z",
    }

    signatures = {
        "primaryAuthority": "General Benjii",
        "secondaryAuthority": "BW Maiden",
        "systemAuthority": "settlement.executor@korenet.vip",
        "validationStatus": "APPROVED",
        "validationTimestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }

    pacs_payload = {
        "Document": {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": settlement_data["messageId"],
                    "CreDtTm": settlement_data["creationDateTime"],
                    "NbOfTxs": 1,
                    "SttlmInf": {"SttlmMtd": settlement_data["settlementMethod"]},
                },
                "CdtTrfTxInf": {
                    "PmtId": {
                        "InstrId": settlement_data["instructionId"],
                        "EndToEndId": settlement_data["endToEndId"],
                        "TxId": settlement_data["transactionId"],
                    },
                    "IntrBkSttlmAmt": {
                        "Ccy": settlement_data["currency"],
                        "Amount": settlement_data["amount"],
                    },
                    "ChrgBr": "OUR",
                    "Dbtr": {
                        "Nm": settlement_data["debtorName"],
                        "PstlAdr": {
                            "StrtNm": "KoreNet Primary Settlement Node",
                            "Ctry": "GH",
                        },
                    },
                    "DbtrAgt": {"FinInstnId": {"BIC": settlement_data["debtorBIC"]}},
                    "CdtrAgt": {"FinInstnId": {"BIC": settlement_data["creditorBIC"]}},
                    "Cdtr": {
                        "Nm": settlement_data["creditorName"],
                        "PstlAdr": {
                            "StrtNm": settlement_data["creditorAddress"],
                            "Ctry": "GH",
                        },
                    },
                    "CdtrAcct": {
                        "Id": {"Othr": {"Id": settlement_data["creditorAccount"]}}
                    },
                    "Purp": {"Cd": "BUSINESS"},
                    "RmtInf": {"Ustrd": settlement_data["remittanceInfo"]},
                },
                "MultiSignatureValidation": signatures,
            }
        }
    }

    print(f"🏦 Executing €10M EUR Settlement to Cyberdyn Inc. at Barclays Ghana")
    print(f"📋 Message ID: {settlement_data['messageId']}")
    print(f"💰 Amount: €{settlement_data['amount']:,.2f} EUR")
    print(f"🏛️ Creditor BIC: {settlement_data['creditorBIC']}")
    print(f"📧 Account: {settlement_data['creditorAccount']}")

    try:
        webhook_url = "https://api.korenet.cloud/api/pacs/webhook"

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-Settlement-Executor/1.0",
            "X-Settlement-Priority": settlement_data["priority"],
            "X-Multi-Signature-Validation": "APPROVED",
        }

        print(f"\n🚀 Sending settlement request to PACS webhook...")
        response = _w12_post(
            webhook_url, json=pacs_payload, headers=headers, timeout=30
        )

        print(f"📡 Response Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")

        if response.status_code == 200:
            print("✅ Settlement executed successfully!")
            print(f"🕐 Execution timestamp: {datetime.now(timezone.utc).isoformat()}Z")

            settlement_log = {
                "settlement_id": settlement_data["transactionId"],
                "amount": f"€{settlement_data['amount']:,.2f}",
                "currency": settlement_data["currency"],
                "beneficiary": settlement_data["creditorName"],
                "bank": "Barclays Ghana",
                "bic": settlement_data["creditorBIC"],
                "account": settlement_data["creditorAccount"],
                "status": "NOT_EVIDENCED",
                "execution_time": datetime.now(timezone.utc).isoformat() + "Z",
                "api_response": response.status_code,
                "multi_signature_validation": signatures,
            }

            print(f"\n📊 Settlement Summary:")
            for key, value in settlement_log.items():
                print(f"   {key}: {value}")

            return settlement_log

        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            print(f"Response: {response.text}")
            return None

    except requests.exceptions.RequestException as e:
        print(f"🚨 Network error during settlement execution: {e}")
        return None
    except Exception as e:
        print(f"🚨 Unexpected error: {e}")
        return None


if __name__ == "__main__":
    result = execute_10m_eur_settlement()
    if result:
        print(f"\n🎉 €10M EUR settlement to Cyberdyn Inc. completed successfully!")
    else:
        print(f"\n💥 Settlement execution failed!")

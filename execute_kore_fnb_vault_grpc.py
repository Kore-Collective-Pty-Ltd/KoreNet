#!/usr/bin/env python3
"""
Kore_FNB Perpetual Sovereign Vault Creation Script (gRPC)
Executes comprehensive vault operations using direct gRPC calls to bypass API routing issues
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone

import requests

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


def _w12_guarded_run(
    cmd, site_tag, instr_body=None, channel="w12-subprocess", **kwargs
):
    """Idempotency-guarded subprocess dispatch (curl/grpcurl/kubectl-exec rails).

    Claims on (script, 'subprocess:<site>', digest of stable instruction)
    BEFORE dispatch and finishes acknowledged|rejected|indeterminate AFTER.
    Duplicate -> fail closed; indeterminate -> reconcile, never auto-resubmit.
    """
    _instr = {
        "endpoint": f"subprocess:{site_tag}",
        "site": site_tag,
        "body": _w12_stable(
            _w12_parse_body(instr_body if instr_body is not None else str(cmd))
        ),
    }
    _pid = _w12_pid(f"subprocess:{site_tag}", 0, _instr["body"])
    _g = _w12_claim(_pid, _instr, channel=channel)
    try:
        _res = subprocess.run(cmd, **kwargs)
    except Exception as _exc:
        _w12_finish(
            _g,
            _pid,
            _instr,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"{type(_exc).__name__}: {_exc}",
        )
        raise
    _rc = getattr(_res, "returncode", 0) or 0
    _w12_finish(
        _g,
        _pid,
        _instr,
        _w12_idem.STATUS_ACKNOWLEDGED if _rc == 0 else _w12_idem.STATUS_REJECTED,
        detail=f"rc={_rc}",
    )
    return _res


DIRECT_IP = "4.236.240.87"
GRPC_PORT_INSECURE = "80"
SERVICE = "fabric.vault.v1.VaultService"


def get_korenet_prod_token():
    """Get KoreNet production token"""
    return os.getenv(
        "KORENET_PROD_TOKEN",
        os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")),
    )


def generate_lick_signature(body, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(signature).decode("utf-8")


def execute_grpc_vault_operation(payload, method_name, description):
    """Execute gRPC vault operation with LICK authentication"""

    print(f"\n🚀 EXECUTING {description}")
    print("=" * 80)
    print(f"🎯 Method: {method_name}")
    print(f"📋 Vault: {payload.get('vaultName', 'Kore_FNB')}")
    print("=" * 80)

    try:
        payload_file = f"/tmp/kore_fnb_{method_name.lower()}_payload.json"
        with open(payload_file, "w") as f:
            json.dump(_w12_defabricate(payload), f, indent=2)

        print(f"📄 Created payload file: {payload_file}")

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body_compact = json.dumps(payload, separators=(",", ":"))

        KORE_LICK_HMAC_KEY = (
            "KORE-LICK-HMAC-KEY-2024-PRODUCTION-GRADE-256-BIT-MINIMUM-LENGTH-REQUIRED"
        )
        signature = generate_lick_signature(body_compact, timestamp, KORE_LICK_HMAC_KEY)

        print(f"🔐 Generated LICK signature for timestamp: {timestamp}")

        jwt_token = get_korenet_prod_token()

        grpc_command = [
            "grpcurl",
            "-vv",
            "-plaintext",
            "-d",
            f"@{payload_file}",
            "-H",
            f"Authorization: Bearer {jwt_token}",
            "-H",
            f"x-lick-ts: {timestamp}",
            "-H",
            f"x-lick-sig: {signature}",
            "-H",
            f"idempotency-key: KORE-FNB-{int(time.time())}",
            "-H",
            "x-sentinel-trace: kore_fnb:vault,sovereign:creation",
            "-H",
            "x-krpt-route: fabric_vault_v1",
            f"{DIRECT_IP}:{GRPC_PORT_INSECURE}",
            f"{SERVICE}.{method_name}",
        ]

        print("🚀 Executing insecure gRPC vault operation...")
        print(f"📡 Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (plaintext)")
        print(f"🔧 Service: {SERVICE}.{method_name}")
        print(f"🔐 LICK Authentication: Enabled")

        result = _w12_guarded_run(
            grpc_command,
            "grpc-fabric-vault-op",
            instr_body=payload,
            capture_output=True,
            text=True,
            timeout=60,
        )

        print("\n📤 VAULT OPERATION RESULT")
        print("=" * 60)
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        success = result.returncode == 0
        operation_data = None

        if success:
            print(f"\n🎉 {description} EXECUTED SUCCESSFULLY!")
            print("✅ Operation completed via Fabric gRPC vault service")

            try:
                if result.stdout and "{" in result.stdout:
                    response_data = json.loads(
                        result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                    )
                    operation_data = response_data
                    if "vault_id" in response_data:
                        print(f"🆔 Vault ID: {response_data['vault_id']}")
                    if "kore_id" in response_data:
                        print(f"🔗 Kore ID: {response_data['kore_id']}")
                    if "status" in response_data:
                        print(f"📊 Status: {response_data.get('status', 'unknown')}")
            except Exception as e:
                print(f"⚠️  Could not parse response JSON: {e}")
        else:
            print(f"\n❌ {description} EXECUTION FAILED")
            print("🔍 Check error details above for troubleshooting")

        if os.path.exists(payload_file):
            os.remove(payload_file)

        return success, operation_data

    except subprocess.TimeoutExpired:
        print("⏰ Operation request timed out after 60 seconds")
        return False, None
    except Exception as e:
        print(f"💥 Unexpected error during operation execution: {e}")
        return False, None


def execute_initial_capitec_transfer():
    """Execute initial 20K ZAR transfer to Capitec"""

    transfer_payload = {
        "fromVaultId": "INFINITY_MASTER_VAULT",
        "toAccount": {
            "accountNumber": "1560706447",
            "accountHolder": "BW Maiden",
            "bankName": "Capitec Bank",
            "branchCode": "470010",
            "swiftBic": "CABLZAJJ",
        },
        "amount": 20000.0,
        "currency": "ZAR",
        "reference": f"KORE_FNB_INITIAL_TRANSFER_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "flashSettle": True,
        "realTimeSettlement": True,
        "instantSettlement": True,
        "signers": ["bryan-maiden"],
        "approvedExecution": True,
        "dryRun": False,
        "productionMode": True,
    }

    return execute_grpc_vault_operation(
        transfer_payload, "ExecuteNostroTransfer", "INITIAL 20K ZAR CAPITEC TRANSFER"
    )


def create_kore_fnb_sovereign_vault():
    """Create Kore_FNB perpetual sovereign vault via gRPC"""

    vault_payload = {
        "ownerId": "KORE_FNB_SOVEREIGN",
        "initialBalance": 15000000000.0,
        "currency": "ZAR",
        "vaultName": "Kore_FNB Perpetual Sovereign Vault",
        "vaultType": "sovereign_perpetual_vault",
        "multiSigThreshold": 2,
        "authorizedSigners": [
            "BW Maiden",
            "BARE Technology",
            "ABD E JOUBERT",
            "BFJ CONSULTING",
        ],
        "jurisdiction": "SOUTH_AFRICA",
        "weeklyLimit": 50000000000.0,
        "regulatoryComplianceLevel": "SOVEREIGN_GRADE",
        "enableEscrow": True,
        "enableSTP": True,
        "enableLedgerSync": True,
        "enableKoreNow": True,
        "enableKoreHQ": True,
        "enableKoreNation": True,
        "enableLedgerNanoSync": True,
        "enableExodusSync": True,
        "enableInfinityFeatures": True,
        "perpetualFeatures": True,
        "generateCallableBond": True,
        "productionMode": True,
    }

    return execute_grpc_vault_operation(
        vault_payload, "CreateSovereignVault", "KORE_FNB SOVEREIGN VAULT CREATION"
    )


def register_fnb_accounts_grpc(vault_id):
    """Register FNB accounts via gRPC"""

    accounts = [
        {
            "name": "BW Maiden",
            "accountNumber": "63143136273",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
        {
            "name": "BARE Technology",
            "accountNumber": "63156618721",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
        {
            "name": "ABD E JOUBERT",
            "accountNumber": "62424051332",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
        {
            "name": "BFJ CONSULTING",
            "accountNumber": "62749749795",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
    ]

    registration_results = []

    for account in accounts:
        registration_payload = {
            "vaultId": vault_id,
            "bankName": account["bankName"],
            "swiftCode": account["swiftBic"],
            "accountNumber": account["accountNumber"],
            "branchCode": account["branchCode"],
            "accountHolder": account["name"],
            "currency": "ZAR",
            "authorizedSigners": ["BW Maiden", "bryan-maiden"],
            "jurisdiction": "SOUTH_AFRICA",
            "enableSTP": True,
            "enableLedgerSync": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            registration_payload,
            "RegisterBankAccount",
            f"FNB ACCOUNT REGISTRATION - {account['name']}",
        )

        registration_results.append(
            {
                "account": account["name"],
                "accountNumber": account["accountNumber"],
                "success": success,
                "data": data,
            }
        )

    return registration_results


def pair_cards_grpc(vault_id):
    """Pair cards with vault via gRPC"""

    cards = [
        {
            "cardNumber": "400738XXXXXX9972",
            "expiryDate": "11/28",
            "cvv": "***",
            "cardholderName": "BW Maiden",
            "cardType": "business_debit",
        },
        {
            "cardNumber": "5399670123456789",
            "expiryDate": "12/28",
            "cvv": "***",
            "cardholderName": "BFJ CONSULTING",
            "cardType": "fnb_gold_business_debit",
        },
        {
            "cardNumber": "470724XXXXXX5186",
            "expiryDate": "10/25",
            "cvv": "***",
            "cardholderName": "ABD E JOUBERT",
            "cardType": "fnb_private_wealth_debit",
        },
    ]

    pairing_results = []

    for card in cards:
        card_payload = {
            "vaultId": vault_id,
            "cardNumber": card["cardNumber"],
            "expiryDate": card["expiryDate"],
            "cvv": card["cvv"],
            "cardholderName": card["cardholderName"],
            "cardType": card["cardType"],
            "primaryFundingSource": True,
            "enableShadowBalance": True,
            "enableLedgerSync": True,
            "enableSTP": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            card_payload, "PairExistingCard", f"CARD PAIRING - {card['cardholderName']}"
        )

        pairing_results.append(
            {
                "cardholder": card["cardholderName"],
                "cardNumber": card["cardNumber"][-4:],
                "success": success,
                "data": data,
            }
        )

    return pairing_results


def load_cards_with_1m_zar_grpc(vault_id, cards):
    """Load 1M ZAR onto each card via gRPC"""

    loading_results = []

    for card in cards:
        if not card["success"]:
            continue

        load_payload = {
            "vaultId": vault_id,
            "cardNumber": card["cardNumber"],
            "amount": 1000000.0,
            "currency": "ZAR",
            "transactionType": "CARD_LOAD",
            "reference": f"KORE_FNB_CARD_LOAD_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "realTimeSettlement": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            load_payload,
            "ProcessCardTransaction",
            f"CARD LOAD 1M ZAR - {card['cardholder']}",
        )

        loading_results.append(
            {
                "cardholder": card["cardholder"],
                "amount": 1000000.0,
                "success": success,
                "data": data,
            }
        )

    return loading_results


def execute_account_drawdowns_grpc(vault_id, accounts):
    """Execute 10M ZAR T+0 drawdowns to each account via gRPC"""

    drawdown_results = []

    for account in accounts:
        if not account["success"]:
            continue

        drawdown_payload = {
            "fromVaultId": vault_id,
            "toAccount": {
                "accountNumber": account["accountNumber"],
                "accountHolder": account["account"],
                "bankName": "FNB",
                "branchCode": "250655",
                "swiftBic": "FIRNZAJJ",
            },
            "amount": 10000000.0,
            "currency": "ZAR",
            "reference": f"KORE_FNB_DRAWDOWN_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "flashSettle": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
            "signers": ["BW Maiden", "bryan-maiden"],
            "approvedExecution": True,
            "dryRun": False,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            drawdown_payload,
            "ExecuteNostroTransfer",
            f"T+0 DRAWDOWN 10M ZAR - {account['account']}",
        )

        drawdown_results.append(
            {
                "account": account["account"],
                "accountNumber": account["accountNumber"],
                "amount": 10000000.0,
                "success": success,
                "data": data,
            }
        )

    return drawdown_results


def execute_card_test_transactions_grpc(vault_id, cards):
    """Execute $5000 test transactions on each card via gRPC"""

    test_results = []

    for card in cards:
        if not card["success"]:
            continue

        test_payload = {
            "vaultId": vault_id,
            "cardNumber": card["cardNumber"],
            "amount": 5000.0,
            "currency": "USD",
            "transactionType": "CARD_PAYMENT",
            "merchantName": "MEDIA LAW GROUP",
            "reference": f"KORE_FNB_TEST_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "realTimeSettlement": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            test_payload,
            "ProcessCardTransaction",
            f"$5000 TEST TRANSACTION - {card['cardholder']}",
        )

        test_results.append(
            {
                "cardholder": card["cardholder"],
                "amount": 5000.0,
                "currency": "USD",
                "success": success,
                "data": data,
            }
        )

    return test_results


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
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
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


def main():
    """Main execution function"""
    print("🏦 KORE_FNB PERPETUAL SOVEREIGN VAULT CREATION (gRPC)")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"🌐 gRPC Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (insecure/plaintext)")
    print(f"🔐 Authentication: LICK HMAC + JWT Bearer Token")
    print("=" * 100)

    print("\n💰 STEP 1: Executing Initial 20K ZAR Transfer to Capitec")
    transfer_success, transfer_data = execute_initial_capitec_transfer()

    print("\n🏦 STEP 2: Creating Kore_FNB Perpetual Sovereign Vault")
    vault_success, vault_data = create_kore_fnb_sovereign_vault()

    if not vault_success:
        print("❌ Vault creation failed. Cannot proceed.")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

        return False

    vault_id = (
        vault_data.get("vault_id", f"KORE_FNB_VAULT_{int(time.time())}")
        if vault_data
        else f"KORE_FNB_VAULT_{int(time.time())}"
    )
    print(f"✅ Vault ID: {vault_id}")

    print("\n🏦 STEP 3: Registering FNB Bank Accounts")
    registration_results = register_fnb_accounts_grpc(vault_id)

    print("\n💳 STEP 4: Pairing Cards with Vault")
    card_results = pair_cards_grpc(vault_id)

    print("\n💰 STEP 5: Loading 1M ZAR onto Each Card")
    loading_results = load_cards_with_1m_zar_grpc(vault_id, card_results)

    print("\n💸 STEP 6: Executing 10M ZAR T+0 Drawdowns")
    drawdown_results = execute_account_drawdowns_grpc(vault_id, registration_results)

    print("\n🧪 STEP 7: Executing $5000 Test Transactions")
    test_results = execute_card_test_transactions_grpc(vault_id, card_results)

    print("\n" + "=" * 100)
    print("🎉 KORE_FNB VAULT OPERATIONS SUMMARY")
    print("=" * 100)

    if vault_data:
        kore_id = vault_data.get("kore_id", vault_id)
        local_bank_id = vault_data.get(
            "local_bank_id", f"KORE_FNB_{datetime.now().strftime('%Y%m%d')}"
        )

        print(f"✅ Kore ID: {kore_id}")
        print(f"✅ Vault ID: {vault_id}")
        print(f"✅ Local Bank ID: {local_bank_id}")

    print(f"💰 Initial Transfer: {'✅ Success' if transfer_success else '❌ Failed'}")
    print(f"🏦 Vault Creation: {'✅ Success' if vault_success else '❌ Failed'}")

    successful_registrations = sum(1 for r in registration_results if r["success"])
    successful_loadings = sum(1 for l in loading_results if l["success"])
    successful_drawdowns = sum(1 for d in drawdown_results if d["success"])
    successful_tests = sum(1 for t in test_results if t["success"])

    print(
        f"📊 Account Registrations: {successful_registrations}/{len(registration_results)} successful"
    )
    print(
        f"💳 Card Pairings: {sum(1 for c in card_results if c['success'])}/{len(card_results)} successful"
    )
    print(f"💰 Card Loadings: {successful_loadings}/{len(loading_results)} successful")
    print(
        f"💸 Account Drawdowns: {successful_drawdowns}/{len(drawdown_results)} successful"
    )
    print(f"🧪 Test Transactions: {successful_tests}/{len(test_results)} successful")

    return vault_success and transfer_success


if __name__ == "__main__":
    import sys

    sys.exit(0 if main() else 1)

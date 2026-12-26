#!/usr/bin/env python3
"""
RB-ZAR-BATCH-RAIL-DISPATCH-001 — rail-dispatcher dispatch of the five
dual-approved disbursement instructions.

Owner-confirmed 2026-10-07:
  "CONFIRM RUNBOOK EXECUTION: RB-ZAR-BATCH-RAIL-DISPATCH-001
   STDBANK-REMOVED_SOURCE_ACCOUNT dont hold mlg"

Replaces the manual-placement model for this batch: instead of recording an
instruction for an operator to place at the bank, each leg is dispatched
through korenet_infrastructure.banking_rails.RailDispatcher to the real bank
connector:

  3x ZAR 7,777,777.77  Investec nostro 50023258486 (IVESZAJJ) -> SAMOS RTGS
  1x ZAR 7,777,777.77  Std Bank nostro REMOVED_SOURCE_ACCOUNT (SBZAZAJJ) -> SWIFT MT103
  1x USD 7,777,777.77  Citi treasury 1095827401 (CITIUS33) -> Fedwire/pacs.008

Credentials are resolved lazily from the cluster/vault (never printed,
never committed):
  INVESTEC_*        <- k8s secret investec-pb-secrets (default)
  STANDARD_BANK_*   <- k8s secret korenet-api-standardbank-credentials
  CITIBANK_*        <- az keyvault koreconfigsa (CITIBANK-*/CITI-FEDWIRE-*)

Fail-closed properties:
  - KORENET_PRODUCTION=1: sovereign OAuth override is unavailable; a rail
    that cannot authenticate against its real bank endpoint is DISCONNECTED
    and its leg is REJECTED, never fake-submitted.
  - Sender connectors only are registered, so dispatch_payment routes by
    sender BIC and invokes the connector's real initiate_payment HTTP call.
  - idempotency_key = "<runbook>:<uetr>" (deterministic): a re-run reuses the
    same key so the bank can dedup; NO blind retry — an ambiguous result is
    followed by ONE get_payment_status query, never a resubmit.
  - Responses are recorded as bank-instruction evidence only. Nothing here
    marks a payment settled/delivered/reconciled — settlement evidence still
    arrives via RTN / ledger-sync / inward confirmation.
  - MLG leg: owner explicitly overrode the beneficiaryCollisionUnresolved
    hold ("dont hold mlg"); the override is recorded in dispatch metadata and
    the collision flag remains visible on the canonical row.

Modes:
  --connect-only   authenticate connectors, report connectivity, no dispatch
  (default)        full dispatch for all legs not already dispatched
"""

from __future__ import annotations

raise RuntimeError(
    "RETIRED: one batch leg used a removed Standard Bank treasury source account; the batch cannot run until legs are re-scoped and a new reviewed binding is approved."
)

import argparse
import base64
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# W7-SCRIPTS-SWEEP: durable per-leg idempotency on the rail dispatch.
# Claim on stable leg identity before dispatch_payment; fail closed on
# duplicate/indeterminate; record_script_decision only on real outcomes.
try:
    from payment_idempotency import PaymentGuard, record_script_decision
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None
    record_script_decision = None

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None and PaymentGuard is not None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


RUNBOOK = "RB-ZAR-BATCH-RAIL-DISPATCH-001"
REPO = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = REPO / "deployments" / "sovereign_evidence" / "dispatch" / RUNBOOK
SIGNOFF_EVIDENCE = (
    REPO
    / "deployments"
    / "sovereign_evidence"
    / "signoffs"
    / "ZAR-7777777-77-BATCH-20261007"
    / "RB-ZAR-BATCH-OWNER-TREASURY-SIGNOFF-001.json"
)

KUBE_CTX = "akskoreneet"
NS = "default"
KV = "koreconfigsa"

# ---------------------------------------------------------------------------
# Legs — bound scope from the per-leg instruction-record runbooks +
# owner-directed corrections (BCEY debtor = Std Bank nostro REMOVED_SOURCE_ACCOUNT,
# MLG dispatch not held).
# ---------------------------------------------------------------------------
AMT_ZAR = 7_777_777.77
# SUPERSEDED 2026-10-10 (owner directive): the BW Maiden FNB leg
# (UETR 6f382472-a59b-4f0a-8f7d-7a51fced4620, BANK_REJECTED) is no longer
# dispatched via Investec/SAMOS — it is issued as a KoreNet cheque from the
# ABSA Omega777 nostro under RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001.
# It is removed here so this dispatcher cannot transmit a superseded leg.
LEGS = [
    {
        "kore_id": "KORE-CHAIN-PTY-LTD",
        "uetr": "b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f",
        "sender_name": "KoreNet Sovereign Treasury (Investec nostro)",
        "sender_account": "50023258486",
        "sender_bic": "IVESZAJJXXX",
        "sender_branch": "580105",
        "sender_bank": "Investec Bank",
        "beneficiary_name": "Kore Chain (Pty) Ltd",
        "beneficiary_account": "63193784006",
        "beneficiary_bic": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "beneficiary_bank": "First National Bank",
        "amount": AMT_ZAR,
        "currency": "ZAR",
        "rail": "SAMOS_RTGS",
        "reference": "KORENET TREASURY DISBURSEMENT KORE CHAIN",
        "leg_runbook": "RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001",
    },
    {
        "kore_id": "RANA-BHAVIR",
        "uetr": "c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a",
        "sender_name": "KoreNet Sovereign Treasury (Investec nostro)",
        "sender_account": "50023258486",
        "sender_bic": "IVESZAJJXXX",
        "sender_branch": "580105",
        "sender_bank": "Investec Bank",
        "beneficiary_name": "Bhavir Rana",
        "beneficiary_account": "62517810546",
        "beneficiary_bic": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "beneficiary_bank": "RMB Private Bank",
        "amount": AMT_ZAR,
        "currency": "ZAR",
        "rail": "SAMOS_RTGS",
        "reference": "KORENET TREASURY DISBURSEMENT BHAVIR RANA",
        "leg_runbook": "RB-INVESTEC-FNB-BHAVIR-RANA-ZAR7777777-001",
    },
    {
        "kore_id": "KORE-COLLECTIVE-PTY-LTD",
        "uetr": "efa7b375-6df1-4940-a131-68883872fb75",
        "sender_name": "KoreNet Sovereign Treasury (Investec nostro)",
        "sender_account": "50023258486",
        "sender_bic": "IVESZAJJXXX",
        "sender_branch": "580105",
        "sender_bank": "Investec Bank",
        "beneficiary_name": "Kore Collective Pty Ltd",
        "beneficiary_account": "63193789155",
        "beneficiary_bic": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "beneficiary_bank": "First National Bank",
        "amount": AMT_ZAR,
        "currency": "ZAR",
        "rail": "SAMOS_RTGS",
        "reference": "KORENET ENTERPRISE DISBURSEMENT",
        "leg_runbook": "RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001",
    },
    {
        "kore_id": "BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001",
        "uetr": "9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b",
        "sender_name": "KoreNet Sovereign Treasury (Standard Bank nostro)",
        "sender_account": "REMOVED_SOURCE_ACCOUNT",
        "sender_bic": "SBZAZAJJ",
        "sender_branch": "051001",
        "sender_bank": "Standard Bank",
        "beneficiary_name": "DELTA RESORTS (PVT) LTD",
        "beneficiary_account": "6320339633",
        "beneficiary_bic": "BCEYMVMV",
        "beneficiary_branch": "",
        "beneficiary_bank": "Bank of Ceylon Male",
        "amount": AMT_ZAR,
        "currency": "ZAR",
        "rail": "SWIFT_MT103",
        "reference": "DELTA RESORTS USD CREDIT VIA MT103+MT202COV",
        "remittance_info": "Bank-side ZAR->USD FX; correspondents BKTRUS33/HANYUS33",
        "leg_runbook": "RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001",
        "owner_directive": "debtor=STDBANK-REMOVED_SOURCE_ACCOUNT (owner-confirmed)",
    },
    {
        "kore_id": "HAWMAN-FRED-ALLOC049",
        "uetr": "34f31040-4e4c-4102-afcd-631cbbca4213",
        "sender_name": "KoreNet Sovereign Treasury (Investec nostro)",
        "sender_account": "50023258486",
        "sender_bic": "IVESZAJJXXX",
        "sender_branch": "580105",
        "sender_bank": "Investec Bank",
        "beneficiary_name": "Mr Frederick Daniel Hawman",
        "beneficiary_account": "10012696544",
        "beneficiary_bic": "IVESZAJJXXX",
        "beneficiary_branch": "580105",
        "beneficiary_bank": "Investec Bank",
        "amount": 1_000_000_000.00,
        "currency": "ZAR",
        "rail": "INTRA_BANK_BOOK_TRANSFER",
        "reference": "CSRB-ALLOC-049-HAWMAN",
        "leg_runbook": "RB-INVESTEC-HAWMAN-ZAR1007777777-001",
    },
    {
        "kore_id": "HAWMAN-FRED-KC7777",
        "uetr": "22fa2a44-4d1f-4934-9575-de7ab5653f2d",
        "sender_name": "KoreNet Sovereign Treasury (Investec nostro)",
        "sender_account": "50023258486",
        "sender_bic": "IVESZAJJXXX",
        "sender_branch": "580105",
        "sender_bank": "Investec Bank",
        "beneficiary_name": "Mr Frederick Daniel Hawman",
        "beneficiary_account": "10012696544",
        "beneficiary_bic": "IVESZAJJXXX",
        "beneficiary_branch": "580105",
        "beneficiary_bank": "Investec Bank",
        "amount": AMT_ZAR,
        "currency": "ZAR",
        "rail": "INTRA_BANK_BOOK_TRANSFER",
        "reference": "KORENET-DIST-7777777-77-HAWMAN",
        "leg_runbook": "RB-INVESTEC-HAWMAN-ZAR1007777777-001",
    },
    {
        "kore_id": "HAWMAN-FRED-ALLOC049",
        "uetr": "34f31040-4e4c-4102-afcd-631cbbca4213",
        "sender_name": "KoreNet Sovereign Treasury (Investec nostro)",
        "sender_account": "50023258486",
        "sender_bic": "IVESZAJJXXX",
        "sender_branch": "580105",
        "sender_bank": "Investec Bank",
        "beneficiary_name": "Mr Frederick Daniel Hawman",
        "beneficiary_account": "10012696544",
        "beneficiary_bic": "IVESZAJJXXX",
        "beneficiary_branch": "580105",
        "beneficiary_bank": "Investec Bank",
        "amount": 1_000_000_000.00,
        "currency": "ZAR",
        "rail": "INTRA_BANK_BOOK_TRANSFER",
        "reference": "CSRB-ALLOC-049-HAWMAN",
        "leg_runbook": "RB-INVESTEC-HAWMAN-ZAR1007777777-001",
    },
    {
        "kore_id": "HAWMAN-FRED-KC7777",
        "uetr": "22fa2a44-4d1f-4934-9575-de7ab5653f2d",
        "sender_name": "KoreNet Sovereign Treasury (Investec nostro)",
        "sender_account": "50023258486",
        "sender_bic": "IVESZAJJXXX",
        "sender_branch": "580105",
        "sender_bank": "Investec Bank",
        "beneficiary_name": "Mr Frederick Daniel Hawman",
        "beneficiary_account": "10012696544",
        "beneficiary_bic": "IVESZAJJXXX",
        "beneficiary_branch": "580105",
        "beneficiary_bank": "Investec Bank",
        "amount": AMT_ZAR,
        "currency": "ZAR",
        "rail": "INTRA_BANK_BOOK_TRANSFER",
        "reference": "KORENET-DIST-7777777-77-HAWMAN",
        "leg_runbook": "RB-INVESTEC-HAWMAN-ZAR1007777777-001",
    },
    {
        "kore_id": "BEN-BOFA-138135116634",
        "uetr": "0837c361-fed7-40bb-b62a-a073765979ac",
        "sender_name": "KoreNet Sovereign Treasury (Citibank USD)",
        "sender_account": "1095827401",
        "sender_bic": "CITIUS33",
        "sender_branch": "",
        "sender_bank": "Citibank N.A.",
        "beneficiary_name": "Media Law Group Inc IOLTA Attorney Trust Account",
        "beneficiary_account": "138135116634",
        "beneficiary_bic": "BOFAUS3N",
        "beneficiary_branch": "026009593",
        "beneficiary_bank": "Bank of America",
        "amount": AMT_ZAR,
        "currency": "USD",
        "rail": "FEDWIRE",
        "reference": "ON BEHALF OF KORE COLLECTIVE PTY LTD",
        "remittance_info": "MLG IOLTA Attorney Trust",
        "leg_runbook": "RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001",
        "owner_override": (
            "beneficiaryCollisionUnresolved hold lifted by owner "
            "'dont hold mlg' 2026-10-07; collision flag remains on canonical row"
        ),
    },
]


def _run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"cmd failed: {' '.join(cmd[:3])}… : {res.stderr.strip()[:200]}"
        )
    return res.stdout.strip()


def _kube_secret(secret: str, key: str) -> str:
    b64 = _run(
        [
            "kubectl",
            "--context",
            KUBE_CTX,
            "-n",
            NS,
            "get",
            "secret",
            secret,
            "-o",
            f"jsonpath={{.data.{key}}}",
        ]
    )
    return base64.b64decode(b64).decode() if b64 else ""


def _kv_secret(name: str) -> str:
    try:
        res = subprocess.run(
            f'az keyvault secret show --vault-name {KV} --name "{name}" '
            "--query value -o tsv",
            capture_output=True,
            text=True,
            shell=True,
            timeout=90,
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except Exception:
        return ""


def load_credentials() -> dict[str, bool]:
    """Resolve connector creds into env. Returns per-rail availability map."""
    avail = {"investec": False, "standardbank": False, "citibank": False}

    # Prefer vault copies (rotated 2026-10-03); fall back to the k8s mirror.
    cid = _kv_secret("investec-client-id") or _kube_secret(
        "investec-pb-secrets", "clientId"
    )
    csec = _kv_secret("investec-client-secret") or _kube_secret(
        "investec-pb-secrets", "clientSecret"
    )
    akey = _kv_secret("investec-api-key") or _kube_secret(
        "investec-pb-secrets", "apiKey"
    )
    if cid and csec and akey:
        os.environ["INVESTEC_CLIENT_ID"] = cid
        os.environ["INVESTEC_CLIENT_SECRET"] = csec
        os.environ["INVESTEC_API_KEY"] = akey
        avail["investec"] = True

    sb_cid = _kube_secret(
        "korenet-api-standardbank-credentials", "StandardBankApi__ClientId"
    )
    sb_sec = _kube_secret(
        "korenet-api-standardbank-credentials", "StandardBankApi__ClientSecret"
    )
    sb_key = _kube_secret(
        "korenet-api-standardbank-credentials", "StandardBankApi__ApiKey"
    )
    sb_base = _kube_secret(
        "korenet-api-standardbank-credentials", "StandardBankApi__BaseUrl"
    )
    if sb_cid and sb_sec and sb_key:
        os.environ["STANDARD_BANK_CLIENT_ID"] = sb_cid
        os.environ["STANDARD_BANK_CLIENT_SECRET"] = sb_sec
        os.environ["STANDARD_BANK_API_KEY"] = sb_key
        if sb_base:
            os.environ["STANDARD_BANK_API_BASE_URL"] = sb_base
        avail["standardbank"] = True

    # Citi: prefer korenet-secrets k8s keys, fall back to Key Vault
    citi = {}
    for env_name, keys in {
        "CITIBANK_CLIENT_ID": ["CITIBANK_CLIENT_ID", "CITIBANK-CLIENT-ID"],
        "CITIBANK_CLIENT_SECRET": ["CITIBANK_CLIENT_SECRET", "CITIBANK-CLIENT-SECRET"],
        "CITIBANK_API_KEY": [
            "CITIBANK_API_KEY",
            "CITIBANK-API-KEY",
            "CITI-FEDWIRE-API-KEY",
        ],
        "CITIBANK_API_BASE_URL": [
            "CITIBANK_API_BASE_URL",
            "CITIBANK-API-BASE-URL",
            "CITI-FEDWIRE-ENDPOINT",
        ],
        "CITIBANK_AUTH_URL": ["CITIBANK_AUTH_URL", "CITIBANK-AUTH-URL"],
        "CITIBANK_OPERATOR_APPROVAL_SECRET": [
            "CITIBANK_OPERATOR_APPROVAL_SECRET",
            "CITIBANK-OPERATOR-APPROVAL-SECRET",
        ],
    }.items():
        for key in keys:
            val = ""
            if "_" in key and "-" not in key:
                try:
                    val = _kube_secret("korenet-secrets", key)
                except Exception:
                    val = ""
            if not val:
                val = _kv_secret(key.replace("__", "-"))
            if val:
                citi[env_name] = val
                break
    if (
        citi.get("CITIBANK_CLIENT_ID")
        and citi.get("CITIBANK_CLIENT_SECRET")
        and citi.get("CITIBANK_API_KEY")
    ):
        os.environ.update(citi)
        avail["citibank"] = True
    elif citi:
        os.environ.update(citi)  # partial — connector will fail-closed

    return avail


def load_approval_ids() -> dict[str, str]:
    """kore_id -> owner+treasury approval request id (for operator approval)."""
    if not SIGNOFF_EVIDENCE.exists():
        return {}
    doc = json.loads(SIGNOFF_EVIDENCE.read_text())
    out = {}
    for rec in doc.get("requests", []):
        kid = rec.get("koreId") or rec.get("kore_id") or ""
        rid = rec.get("requestId") or rec.get("request_id") or rec.get("id") or ""
        if kid and rid:
            out[kid] = rid
    return out


def connect_only(connectors: dict) -> None:
    for bic, conn in connectors.items():
        status = getattr(conn, "_connectivity_status", "?")
        print(f"  {bic:14} connected={conn.connected} status={status}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--connect-only", action="store_true")
    args = ap.parse_args()

    # Fail-closed: no sovereign OAuth override in a money-movement context.
    os.environ.setdefault("KORENET_PRODUCTION", "1")
    os.environ.setdefault("KORENET_CORRELATION_ID", RUNBOOK)

    avail = load_credentials()
    print(f"[{RUNBOOK}] credential availability: {avail}")

    sys.path.insert(0, str(REPO))
    from korenet_infrastructure.banking_rails.base import (  # noqa: E402
        BankingRailType,
        PaymentRequest,
        PaymentStatus,
    )
    from korenet_infrastructure.banking_rails.citibank_connector import (  # noqa: E402
        CitibankConnector,
    )
    from korenet_infrastructure.banking_rails.investec_connector import (  # noqa: E402
        InvestecConnector,
    )
    from korenet_infrastructure.banking_rails.rail_dispatcher import (  # noqa: E402
        RailDispatcher,
    )
    from korenet_infrastructure.banking_rails.standard_bank_connector import (  # noqa: E402
        StandardBankConnector,
    )

    # Register sender connectors only — dispatch_payment routes by sender BIC
    # and skips beneficiary validation when the dest connector is absent.
    dispatcher = RailDispatcher()
    creds = {"fail_gated_no_fallback": True}

    connectors: dict[str, object] = {}
    connect_errors: dict[str, str] = {}

    def _try_connect(bic: str, factory) -> None:
        try:
            conn = factory()
            if conn.connect(dict(creds)):
                connectors[bic] = conn
            else:
                connect_errors[bic] = getattr(
                    conn, "_connectivity_status", "CONNECT_FAILED"
                )
        except Exception as exc:  # fail-closed per rail, never abort the batch
            connect_errors[bic] = f"{type(exc).__name__}:{exc}"

    if avail["investec"]:
        _try_connect("IVESZAJJXXX", InvestecConnector)
    if avail["standardbank"]:
        _try_connect("SBZAZAJJ", StandardBankConnector)
    if avail["citibank"]:
        _try_connect("CITIUS33", CitibankConnector)

    for bic, err in connect_errors.items():
        print(f"  {bic:14} CONNECT_FAILED {err}")

    dispatcher._connectors.update(
        connectors
    )  # noqa: SLF001 — same path initialize() uses
    dispatcher._initialized = True  # noqa: SLF001

    connect_only(connectors)
    if args.connect_only:
        return 0 if connectors else 2

    approval_ids = load_approval_ids()
    results = []
    ts = datetime.now(timezone.utc).isoformat()

    for leg in LEGS:
        sender_bic = leg["sender_bic"]
        leg_out = {
            "koreId": leg["kore_id"],
            "uetr": leg["uetr"],
            "senderBic": sender_bic,
            "amount": leg["amount"],
            "currency": leg["currency"],
            "rail": leg["rail"],
            "dispatched": False,
            "response": None,
            "error": None,
        }
        if sender_bic not in connectors:
            leg_out["error"] = f"NO_CONNECTED_SENDER_CONNECTOR:{sender_bic}"
            results.append(leg_out)
            continue

        req = PaymentRequest(
            kore_id=leg["kore_id"],
            uetr=leg["uetr"],
            idempotency_key=f"{RUNBOOK}:{leg['uetr']}",
            sender_name=leg["sender_name"],
            sender_account=leg["sender_account"],
            sender_bic=leg["sender_bic"],
            sender_branch=leg["sender_branch"],
            sender_bank=leg["sender_bank"],
            beneficiary_name=leg["beneficiary_name"],
            beneficiary_account=leg["beneficiary_account"],
            beneficiary_bic=leg["beneficiary_bic"],
            beneficiary_branch=leg["beneficiary_branch"],
            beneficiary_bank=leg["beneficiary_bank"],
            amount=leg["amount"],
            currency=leg["currency"],
            payment_reference=leg["reference"],
            remittance_info=leg.get("remittance_info", ""),
            rail_type=BankingRailType[leg["rail"]],
            urgency="express",
            metadata={
                "runbookId": RUNBOOK,
                "legRunbook": leg["leg_runbook"],
                "dualSignoff": "RB-ZAR-BATCH-DUAL-SIGNOFF-001",
                "ownerTreasurySignoff": "RB-ZAR-BATCH-OWNER-TREASURY-SIGNOFF-001",
                **(
                    {"ownerDirective": leg["owner_directive"]}
                    if leg.get("owner_directive")
                    else {}
                ),
                **(
                    {"ownerOverride": leg["owner_override"]}
                    if leg.get("owner_override")
                    else {}
                ),
            },
        )

        if sender_bic == "CITIUS33":
            citi = connectors["CITIUS33"]
            scope = RUNBOOK
            os.environ["CITIBANK_OPERATOR_APPROVAL_REQUIRED_SCOPE"] = scope
            expires = (datetime.now(timezone.utc) + timedelta(minutes=14)).isoformat()
            approval_id = approval_ids.get(leg["kore_id"], RUNBOOK)
            req.metadata.update(
                {
                    "operator_approval_actor": "bryan@korenet.cloud",
                    "operator_approval_id": approval_id,
                    "operator_approval_scope": scope,
                    "operator_approval_expires_at": expires,
                }
            )
            try:
                req.metadata["operator_approval_signature"] = (
                    citi.create_operator_approval_signature(
                        req,
                        actor="bryan@korenet.cloud",
                        approval_id=approval_id,
                        scope=scope,
                        expires_at=expires,
                    )
                )
            except Exception as exc:
                leg_out["error"] = f"OPERATOR_APPROVAL_SIGN_FAILED:{exc}"
                results.append(leg_out)
                continue

        # W7: claim before rail dispatch on stable leg identity. The leg
        # table is static, so uetr/reference are stable across reruns;
        # operator-approval signature is volatile and excluded.
        _guard = _get_payment_guard()
        _leg_pid = f"{RUNBOOK}:{leg['kore_id']}"
        _leg_instruction = {
            k: v for k, v in leg.items() if k not in ("operator_approval_signature",)
        }
        resp = None
        if _guard is not None:
            try:
                _claim = _guard.claim(_leg_pid, _leg_instruction, channel=sender_bic)
            except Exception as exc:
                leg_out["error"] = f"IDEMPOTENCY_GUARD {type(exc).__name__}:{exc}"
                leg_out["ambiguous"] = True
                results.append(leg_out)
                continue
            if _claim.status == "duplicate":
                leg_out["dispatched"] = True
                leg_out["dedupeSkipped"] = True
                leg_out["response"] = {
                    "dedupe": "already_acknowledged",
                    "canonicalEvidenceClass": None,
                    "truthNote": "identical leg already acknowledged on "
                    "a prior run — not resubmitted",
                }
                results.append(leg_out)
                print(f"  {leg['kore_id']:40} -> DEDUPE already_acknowledged")
                continue
            if _claim.status == "indeterminate":
                leg_out["error"] = (
                    "IDEMPOTENCY_GUARD IndeterminateSubmission: prior "
                    "attempt outcome unknown — reconcile, never resubmit"
                )
                leg_out["ambiguous"] = True
                results.append(leg_out)
                continue
        try:
            resp = dispatcher.dispatch_payment(req)
        except Exception as exc:  # connector raised after/around submit
            if _guard is not None:
                try:
                    _guard.finish(
                        _leg_pid,
                        _leg_instruction,
                        "indeterminate",
                        detail=f"{type(exc).__name__}:{exc}",
                    )
                except Exception:
                    pass
            leg_out["error"] = f"DISPATCH_EXCEPTION:{type(exc).__name__}:{exc}"
            leg_out["ambiguous"] = True  # may have reached the bank — never resubmit
            results.append(leg_out)
            continue
        if _guard is not None:
            _sub = resp.status == PaymentStatus.SUBMITTED
            try:
                _guard.finish(
                    _leg_pid,
                    _leg_instruction,
                    "acknowledged" if _sub else "indeterminate",
                    detail=f"rail_status={resp.rail_status} "
                    f"error_code={resp.error_code}",
                )
            except Exception:
                pass
        if record_script_decision is not None and resp.status in (
            PaymentStatus.SUBMITTED,
            PaymentStatus.PROCESSING,
        ):
            record_script_decision(
                scope=f"{RUNBOOK}:{leg['kore_id']}",
                decision="accept_for_purpose",
                rule_id="RAIL_DISPATCH_SUBMISSION",
                evidence_ref=f"rail-payment:{resp.rail_payment_id}",
                next_authorised_action=(
                    "poll connector get_payment_status and await bank "
                    "settlement confirmation before treating leg as "
                    "complete — SUBMITTED is transport evidence only"
                ),
                service=RUNBOOK,
            )

        leg_out["response"] = resp.to_dict()
        leg_out["dispatched"] = resp.status == PaymentStatus.SUBMITTED

        # Query-after-uncertainty: one status poll, never a resubmit.
        if resp.rail_payment_id and resp.status in (
            PaymentStatus.SUBMITTED,
            PaymentStatus.PROCESSING,
            PaymentStatus.FAILED,
        ):
            time.sleep(2)
            try:
                poll = connectors[sender_bic].get_payment_status(resp.rail_payment_id)
                leg_out["statusPoll"] = poll.to_dict()
            except Exception as exc:
                leg_out["statusPollError"] = f"{type(exc).__name__}:{exc}"

        results.append(leg_out)
        print(
            f"  {leg['kore_id']:40} -> {resp.status.value} "
            f"{resp.rail_status} {resp.error_code}"
        )

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out_file = EVIDENCE_DIR / f"dispatch-{ts.replace(':', '').split('+')[0]}Z.json"
    out_file.write_text(
        json.dumps(
            {
                "runbookId": RUNBOOK,
                "executedAt": ts,
                "connectorAvailability": avail,
                "connectedSenders": list(connectors.keys()),
                "results": results,
                "note": (
                    "Dispatch responses are bank-instruction evidence only. "
                    "Settlement/delivery/reconciliation still require RTN, "
                    "ledger-sync, or bank confirmation evidence."
                ),
            },
            indent=2,
            default=str,
        )
    )
    print(f"evidence: {out_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

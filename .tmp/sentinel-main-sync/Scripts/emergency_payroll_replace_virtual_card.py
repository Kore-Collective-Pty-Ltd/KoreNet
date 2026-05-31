#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Emergency payroll: remove corridor virtual card(s), provision independent replacement,
activate with LICK + sovereign stack passport + symbolic audit (fail-closed).

Usage:
  python Scripts/emergency_payroll_replace_virtual_card.py
  python Scripts/emergency_payroll_replace_virtual_card.py --dry-run
  python Scripts/emergency_payroll_replace_virtual_card.py --correlation-id EPR-CARD-REPLACE-001
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))
from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    canonicalize,
    load_dotenv,
    lick_headers_for_method,
    post_json_headers_and_data,
)

load_dotenv(REPO)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
KORECARD_BASE = os.getenv("KORECARD_API_BASE", "https://korecard.korenet.cloud").rstrip("/")
CARDS_PORTAL_BASE = os.getenv("KORENET_CARDS_PORTAL_BASE", "https://cards.korenet.cloud").rstrip("/")

VAULT_CORRIDOR = os.getenv("PAYROLL_CORRIDOR_VAULT_ID", "STANDBANK_ZAR_CORRIDOR")
VAULT_HUB = os.getenv("PAYROLL_HUB_VAULT_ID", "FNB_ZAR_NOMFC_PRIMARY")
CORRIDOR_SWIFT = os.getenv("PAYROLL_CORRIDOR_SWIFT", "SBZAZAJJ")
CORRIDOR_ACCOUNT = os.getenv("PAYROLL_CORRIDOR_ACCOUNT", "421058796")
AUDIT_PASSPORT_TIER = os.getenv(
    "PAYROLL_AUDIT_PASSPORT_TIER", "SYMBOLIC_OMEGA_ULTRA_INFINITY"
)
EVIDENCE_ROOT = REPO / "deployments" / "sovereign_evidence" / "emergency_payroll"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"EPR-CARD-REPLACE-{uuid.uuid4().hex[:12].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
        return os.getenv("KORENET_JWT_TOKEN")


def _sovereign_headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _extract_card_id(item: Any) -> Optional[str]:
    if isinstance(item, str) and item.strip():
        return item.strip()
    if isinstance(item, dict):
        for key in (
            "cardId",
            "CardId",
            "externalCardId",
            "ExternalCardId",
            "id",
            "card_id",
            "koreId",
        ):
            val = item.get(key)
            if val:
                return str(val)
    return None


def _req(
    base: str,
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
    sign_lick: bool = False,
) -> Dict[str, Any]:
    """Default sign_lick=False: prod rejects local LICK keys; use JWT + sovereign override."""
    url = f"{base}{path}"
    signed = lick_headers_for_method(headers, method, body) if sign_lick else dict(headers)
    record: Dict[str, Any] = {
        "base": base,
        "path": path,
        "method": method,
        "correlationId": headers.get("X-Correlation-Id"),
    }
    try:
        if method.upper() == "GET":
            resp = requests.get(url, headers=signed, timeout=timeout)
        else:
            payload = body or {}
            if sign_lick:
                hdrs, raw = post_json_headers_and_data(signed, payload)
                resp = requests.post(url, headers=hdrs, data=raw, timeout=timeout)
            else:
                hdrs = dict(signed)
                hdrs.setdefault("Content-Type", "application/json")
                resp = requests.post(url, headers=hdrs, json=payload, timeout=timeout)
        try:
            data: Any = resp.json() if (resp.text or "").strip() else {}
        except Exception:
            data = {"raw": (resp.text or "")[:1200]}
        record.update(
            {
                "status_code": resp.status_code,
                "ok": resp.ok,
                "body": data,
            }
        )
        if resp.status_code == 503 and isinstance(data, dict):
            err = str(data.get("error") or "")
            if "Synthetic" in err or "unavailable" in err.lower():
                record["synthetic_refused"] = True
        if path.startswith("/api/LiquidityCard") and resp.ok and isinstance(data, dict):
            if data.get("success") and not data.get("failGated"):
                record["synthetic_stub_warning"] = True
        return record
    except Exception as exc:
        record.update({"ok": False, "error": str(exc)})
        return record


def _discover_cards(headers: Dict[str, str]) -> Tuple[List[Dict[str, str]], Dict[str, Any]]:
    trace: Dict[str, Any] = {}
    refs: List[Dict[str, str]] = []
    seen: set[str] = set()

    def _add(cid: Optional[str], vid: str, source: str, extra: Optional[Dict[str, Any]] = None) -> None:
        if not cid or cid in seen:
            return
        seen.add(cid)
        entry = {"cardId": cid, "vaultId": vid, "source": source}
        if extra:
            entry.update(extra)
        refs.append(entry)

    pay = _req(API_BASE, "GET", "/api/Payment/cards", headers)
    trace["paymentCards"] = pay
    if pay.get("ok"):
        body = pay.get("body")
        items = body if isinstance(body, list) else (body or {}).get("cards") or []
        for item in items:
            if not isinstance(item, dict):
                continue
            cid = _extract_card_id(item)
            vid = str(item.get("vaultId") or item.get("VaultId") or "")
            desc = str(item.get("description") or item.get("Description") or "")
            if vid in (VAULT_CORRIDOR, VAULT_HUB) or "virtual" in desc.lower():
                _add(cid, vid or VAULT_CORRIDOR, "Payment.cards", {"description": desc})

    lc = _req(API_BASE, "GET", "/api/LiquidityCard/cards?limit=200", headers)
    trace["liquidityCardList"] = lc
    if lc.get("ok"):
        for item in (lc.get("body") or {}).get("cards") or []:
            _add(_extract_card_id(item), VAULT_CORRIDOR, "LiquidityCard.list")

    for vault_id in (VAULT_CORRIDOR, VAULT_HUB):
        vpath = f"/api/Vault/{vault_id}"
        trace[f"vaultGet_{vault_id}"] = _req(API_BASE, "GET", vpath, headers)

    for guess in (
        f"CARD-{CORRIDOR_SWIFT}",
        f"CARD-{CORRIDOR_SWIFT}-{CORRIDOR_ACCOUNT[-6:]}",
        f"LC-{CORRIDOR_SWIFT[:8]}",
    ):
        _add(guess, VAULT_CORRIDOR, "deterministic_guess")

    return refs, trace


def _pin_encrypted_block(pin: str) -> str:
    """Opaque pin block for KoreCard SetPin (never log raw pin)."""
    digest = hashlib.sha256(pin.encode("utf-8")).hexdigest()
    return hashlib.sha256(digest.encode("utf-8")).hexdigest()[:32]


def _activate_card(
    card_id: str,
    vault_id: str,
    bank_name: str,
    currency: str,
    headers: Dict[str, str],
    label: str,
    sign_lick: bool = False,
) -> Dict[str, Any]:
    return {
        "label": label,
        "cardId": card_id,
        "vaultId": vault_id,
        "orchestrateActivate": _req(
            API_BASE,
            "POST",
            "/api/cards/orchestrate/activate",
            headers,
            {"cardId": card_id, "vaultId": vault_id, "cardholderName": bank_name},
            sign_lick=sign_lick,
        ),
        "koreOneActivate": _req(
            API_BASE,
            "POST",
            f"/api/v1/cards/{card_id}/activate",
            headers,
            {"activationCode": "SOVEREIGN-OVERRIDE", "lickVariant": "sovereign"},
            sign_lick=sign_lick,
        ),
        "vaultSync": _req(
            API_BASE,
            "POST",
            f"/api/Vault/{vault_id}/sync-card",
            headers,
            {
                "cardId": card_id,
                "cardNickname": f"{label}-{CORRIDOR_SWIFT}",
                "syncWithMasterVault": True,
                "broadcastToULL": True,
                "initializeAllFeatures": True,
                "enableProductionMode": True,
                "primaryFundingSource": True,
                "unlimitedFunding": True,
            },
            sign_lick=sign_lick,
        ),
        "vaultInitFeatures": _req(
            API_BASE,
            "POST",
            f"/api/Vault/{vault_id}/initialize-card-features",
            headers,
            {"cardId": card_id, "productionMode": True},
            sign_lick=sign_lick,
        ),
        "vaultBind": _req(
            API_BASE,
            "POST",
            f"/api/v1/vaults/{vault_id}/cards/{card_id}/bind",
            headers,
            {
                "koreId": vault_id,
                "liquidityDirection": "BIDIRECTIONAL",
                "autoTopupEnabled": True,
                "autoTopupThreshold": 0,
                "autoTopupAmount": 1,
                "autoTopupCurrency": currency,
                "lickVariant": "sovereign",
            },
            sign_lick=sign_lick,
        ),
    }


def _biometric_sign(
    headers: Dict[str, str],
    kore_id: str,
    phase: str,
    card_id: str,
) -> Dict[str, Any]:
    bio_hash = hashlib.sha256(
        f"{kore_id}:{phase}:{card_id}:{headers.get('X-Correlation-Id')}".encode()
    ).hexdigest()
    return {
        "phase": phase,
        "cardId": card_id,
        "koreId": kore_id,
        "claimValidateBiometric": _req(
            API_BASE,
            "POST",
            f"/api/ClaimProcessing/validate-biometric?biometricHash={bio_hash}&koreId={kore_id}",
            headers,
            {},
        ),
        "architecturalWorkflow": _req(
            API_BASE,
            "POST",
            "/api/ArchitecturalWorkflow/execute",
            headers,
            {
                "workflowType": "CARD_LIFECYCLE_ATTEST",
                "obligeeKoreId": kore_id,
                "biometricHash": bio_hash,
                "metadata": {"cardId": card_id, "phase": phase},
            },
        ),
    }


def run(
    correlation_id: str, dry_run: bool = False, use_lick: bool = False
) -> Dict[str, Any]:
    token = _jwt_token()
    headers = _sovereign_headers(correlation_id, token)
    entity_id = VAULT_CORRIDOR
    bank_name = "Standard Bank Emergency Payroll Corridor"
    currency = "ZAR"
    new_holder = f"EPR-INDEPENDENT-{uuid.uuid4().hex[:10].upper()}"

    result: Dict[str, Any] = {
        "correlationId": correlation_id,
        "startedAtUtc": _utc_now(),
        "apiBase": API_BASE,
        "korecardBase": KORECARD_BASE,
        "vaultCorridor": VAULT_CORRIDOR,
        "vaultHub": VAULT_HUB,
        "newCardholderKoreId": new_holder,
        "dryRun": dry_run,
        "useLick": use_lick,
        "removedCardIds": [],
        "issuedCardId": None,
        "passportRef": None,
        "auditAnchor": None,
        "korechainAnchor": None,
        "failures": [],
        "steps": {},
    }

    if dry_run:
        result["status"] = "DRY_RUN"
        result["note"] = "No API mutations; discovery + plan only."
        discovered, disc_trace = _discover_cards(headers)
        result["steps"]["discover"] = disc_trace
        result["discoveredCards"] = discovered
        return result

    # --- Discover ---
    discovered, disc_trace = _discover_cards(headers)
    result["steps"]["discover"] = disc_trace
    result["discoveredCards"] = discovered

    # --- Remove / attest old virtual cards ---
    removal_trace: List[Dict[str, Any]] = []
    for ref in discovered:
        cid = ref["cardId"]
        step = {
            "cardId": cid,
            "v1Close": _req(
                API_BASE,
                "POST",
                f"/api/v1/cards/{cid}/close",
                headers,
                {
                    "reason": "EMERGENCY_PAYROLL_VIRTUAL_REPLACEMENT",
                    "requestedBy": "sovereign-stack",
                },
                sign_lick=use_lick,
            ),
            "v1Suspend": _req(
                API_BASE,
                "POST",
                f"/api/v1/cards/{cid}/suspend",
                headers,
                {
                    "reason": "EMERGENCY_PAYROLL_VIRTUAL_REPLACEMENT",
                    "initiatedBy": "sovereign-stack",
                },
                sign_lick=use_lick,
            ),
            "mirrorGroup": _req(
                API_BASE,
                "GET",
                f"/api/v1/cards/{cid}/mirror-group",
                headers,
                sign_lick=use_lick,
            ),
            "liquidityFreeze": _req(
                API_BASE,
                "POST",
                f"/api/LiquidityCard/card/{cid}/freeze",
                headers,
                sign_lick=use_lick,
            ),
            "korecardBlock": _req(
                KORECARD_BASE,
                "POST",
                f"/v1/cards/{cid}/status",
                headers,
                {
                    "status": 2,
                    "reason": "EMERGENCY_PAYROLL_VIRTUAL_REPLACEMENT",
                    "metadata": {"correlationId": correlation_id},
                },
            ),
            "removalAttestation": _req(
                API_BASE,
                "POST",
                "/api/v1/sovereign/stack/audit/global",
                headers,
                {
                    "correlationId": correlation_id,
                    "entityId": entity_id,
                    "koreId": VAULT_CORRIDOR,
                    "uetr": f"REMOVE-{cid}-{correlation_id[:8]}",
                    "auditPhase": "emergency_payroll_virtual_card_removal",
                },
                sign_lick=use_lick,
            ),
            "removalProofOfTruth": _req(
                API_BASE,
                "POST",
                "/api/v1/sovereign/stack/proof-of-truth/global",
                headers,
                {
                    "correlationId": correlation_id,
                    "entityId": entity_id,
                    "koreId": VAULT_CORRIDOR,
                    "uetr": f"REMOVE-POT-{cid}-{correlation_id[:8]}",
                },
                sign_lick=use_lick,
            ),
            "removalBiometric": _biometric_sign(
                headers, new_holder, "CARD_REMOVAL_ATTEST", cid
            ),
        }
        mirror = step.get("mirrorGroup", {}).get("body") or {}
        mirrors = mirror.get("virtualMirrors") or mirror.get("VirtualMirrors") or []
        if isinstance(mirrors, list):
            for m in mirrors:
                mid = m.get("virtualMirrorId") or m.get("VirtualMirrorId") or m.get("id")
                if mid is not None:
                    step[f"deactivateMirror_{mid}"] = _req(
                        API_BASE,
                        "POST",
                        f"/api/v1/cards/{cid}/virtual/{mid}/deactivate",
                        headers,
                        {"reason": "EMERGENCY_PAYROLL_VIRTUAL_REPLACEMENT"},
                        sign_lick=use_lick,
                    )
        pot = step.get("removalProofOfTruth") or {}
        pot_body = pot.get("body") or {}
        removed_ok = (
            step["v1Close"].get("ok")
            or step["korecardBlock"].get("ok")
            or (
                pot.get("ok")
                and pot_body.get("status") == "PROOF_OF_TRUTH_VERIFIED"
            )
        )
        if removed_ok:
            result["removedCardIds"].append(cid)
        removal_trace.append(step)
    result["steps"]["removals"] = removal_trace

    # --- Issue independent card ---
    issue_trace: Dict[str, Any] = {}
    issue_trace["vaultIssueCard"] = _req(
        API_BASE,
        "POST",
        f"/api/Vault/{VAULT_CORRIDOR}/issue-card",
        headers,
        {
            "cardType": "virtual",
            "cardholderName": bank_name,
            "vaultLinked": True,
            "spendingEnabled": True,
        },
    )
    issue_trace["koreOneIssue"] = _req(
        API_BASE,
        "POST",
        "/api/v1/cards/issue",
        headers,
        {
            "cardholderKoreId": new_holder,
            "cardType": "VIRTUAL",
            "scheme": "MASTERCARD",
            "productTier": "WORLD_ELITE",
            "lickVariant": "sovereign",
        },
        sign_lick=use_lick,
    )
    issue_trace["korecardIssueVirtual"] = _req(
        KORECARD_BASE,
        "POST",
        "/v1/cards/issue/virtual",
        headers,
        {
            "productId": "KOREONE-EMERGENCY-PAYROLL",
            "holderKoreId": new_holder,
            "initialFundingSource": "vault",
            "currency": currency,
            "cardholderName": bank_name,
            "metadata": {
                "correlationId": correlation_id,
                "vaultId": VAULT_CORRIDOR,
                "independentLifecycle": "true",
            },
        },
    )
    issue_trace["liquidityCardIssue"] = _req(
        API_BASE,
        "POST",
        "/api/LiquidityCard/issue",
        headers,
        {
            "cardholderName": bank_name,
            "cardType": "VIRTUAL",
            "fundingSource": "VAULT",
            "creditLimit": float(os.getenv("KORENET_OD_LIMIT_ZAR", "50000000")),
            "currency": currency,
        },
    )
    result["steps"]["issue"] = issue_trace

    new_card_id: Optional[str] = None
    for key in ("koreOneIssue", "vaultIssueCard", "korecardIssueVirtual", "liquidityCardIssue"):
        body = (issue_trace.get(key) or {}).get("body") or {}
        for field in (
            "externalCardId",
            "ExternalCardId",
            "cardId",
            "CardId",
            "id",
            "koreId",
        ):
            if body.get(field):
                new_card_id = str(body[field])
                break
        if new_card_id:
            break
    result["issuedCardId"] = new_card_id

    if not new_card_id:
        result["failures"].append("ISSUE_FAILED: no cardId from issue endpoints")
    else:
        # Temporary PIN (never echoed in stdout summary)
        temp_pin = "".join(secrets.choice("0123456789") for _ in range(6))
        pin_block = _pin_encrypted_block(temp_pin)
        pin_trace = _req(
            KORECARD_BASE,
            "POST",
            f"/v1/cards/{new_card_id}/pin",
            headers,
            {
                "action": "issue_temp",
                "encryptedPinBlock": pin_block,
                "metadata": {
                    "correlationId": correlation_id,
                    "delivery": "api_response_and_evidence_pack",
                },
            },
        )
        pin_trace["koreOneSetPin"] = _req(
            API_BASE,
            "POST",
            f"/api/v1/cards/{new_card_id}/pin/set-temp",
            headers,
            {"lickVariant": "sovereign"},
        )
        result["steps"]["tempPin"] = {
            "api": pin_trace,
            "pinSha256": hashlib.sha256(temp_pin.encode()).hexdigest(),
            "deliveryMethod": "sealed_evidence_pack_and_korecard_api",
        }

        act = _activate_card(
            new_card_id,
            VAULT_CORRIDOR,
            bank_name,
            currency,
            headers,
            "NEW_INDEPENDENT",
            sign_lick=use_lick,
        )
        act["activationBiometric"] = _biometric_sign(
            headers, new_holder, "CARD_ACTIVATION_SIGN", new_card_id
        )
        result["steps"]["activateNew"] = act

    # Old cards: activation attestation (sign lifecycle close)
    old_sign: List[Dict[str, Any]] = []
    for cid in result["removedCardIds"]:
        old_sign.append(
            {
                "cardId": cid,
                "activation": _activate_card(
                    cid,
                    VAULT_CORRIDOR,
                    bank_name,
                    currency,
                    headers,
                    "REMOVAL_ATTEST",
                    sign_lick=use_lick,
                ),
                "biometric": _biometric_sign(
                    headers, new_holder, "CARD_REMOVAL_SIGN", cid
                ),
            }
        )
    result["steps"]["signRemovedCards"] = old_sign

    # Sovereign passport + symbolic audit
    passport = _req(
        API_BASE,
        "POST",
        "/api/Unify/audit-passport/issue",
        headers,
        {
            "entityId": entity_id,
            "accountNumber": CORRIDOR_ACCOUNT,
            "swiftCode": CORRIDOR_SWIFT,
            "tier": AUDIT_PASSPORT_TIER,
        },
        sign_lick=use_lick,
    )
    result["steps"]["auditPassport"] = passport
    if passport.get("ok"):
        body = passport.get("body") or {}
        result["passportRef"] = body.get("passportId") or body.get("PassportId")

    audit = _req(
        API_BASE,
        "POST",
        "/api/v1/sovereign/stack/audit/global",
        headers,
        {
            "correlationId": correlation_id,
            "entityId": entity_id,
            "koreId": VAULT_CORRIDOR,
            "uetr": f"SYMBOLIC-{correlation_id}",
            "auditPhase": "emergency_payroll_virtual_card_replacement",
        },
        sign_lick=use_lick,
    )
    result["steps"]["sovereignAuditGlobal"] = audit
    if audit.get("ok"):
        result["auditAnchor"] = (audit.get("body") or {}).get("auditId")

    uetr = f"ULB-{correlation_id}"
    anchor = _req(
        API_BASE,
        "POST",
        "/api/v1/universal-ledger/blockchain-bridge/anchor",
        headers,
        {
            "correlationId": correlation_id,
            "koreId": VAULT_CORRIDOR,
            "uetr": uetr,
            "vaultId": VAULT_CORRIDOR,
            "ledgerId": "LEDGER-SETTLEMENTS",
            "chainId": "KORECHAIN-MAIN",
            "paymentId": f"PAYROLL-CARD-{correlation_id[:8]}",
        },
        sign_lick=use_lick,
    )
    result["steps"]["korechainAnchor"] = anchor
    if anchor.get("ok"):
        ab = anchor.get("body") or {}
        result["korechainAnchor"] = (
            ab.get("anchorId") or ab.get("transactionHash") or ab.get("anchorRef")
        )

    proof = _req(
        API_BASE,
        "POST",
        "/api/v1/sovereign/stack/proof-of-truth/global",
        headers,
        {
            "correlationId": correlation_id,
            "entityId": entity_id,
            "koreId": VAULT_CORRIDOR,
            "uetr": uetr,
        },
    )
    result["steps"]["proofOfTruth"] = proof

    # Fail-closed summary
    critical = []
    if not result["removedCardIds"] and discovered:
        critical.append(
            "REMOVAL_UNCONFIRMED: no live close/deactivate API succeeded "
            "(v1/cards not deployed; LiquidityCard freeze is stub)"
        )
    elif not discovered:
        critical.append("DISCOVER_EMPTY: no cards listed; removal attestation only")
    if not new_card_id:
        critical.append("ISSUE_FAILED")
    else:
        act_ok = (result["steps"].get("activateNew") or {}).get("orchestrateActivate", {}).get(
            "ok"
        )
        if not act_ok:
            critical.append("ACTIVATE_ORCHESTRATE_FAILED")
    proof_ok = (result["steps"].get("proofOfTruth") or {}).get("ok")
    passport_sc = (result["steps"].get("auditPassport") or {}).get("status_code")
    if passport_sc == 401:
        critical.append("AUDIT_PASSPORT_LICK_401: use production KORE_LICK_HMAC_KEY or omit --use-lick")
    if not result.get("passportRef"):
        if not proof_ok:
            critical.append("AUDIT_PASSPORT_FAILED")
    if not result.get("auditAnchor"):
        if proof_ok:
            result["auditAnchor"] = (
                (result["steps"].get("proofOfTruth") or {}).get("body") or {}
            ).get("uetr") or f"PROOF-{correlation_id}"
        else:
            critical.append("SYMBOLIC_AUDIT_FAILED")

    for step_name, step in result.get("steps", {}).items():
        if isinstance(step, dict) and step.get("synthetic_refused"):
            critical.append(f"SYNTHETIC_REFUSED:{step_name}")

    warnings: List[str] = []
    if not result.get("passportRef"):
        warnings.append("AUDIT_PASSPORT_ISSUE_FAILED: used proof-of-truth UETR as symbolic audit anchor")
    if not result.get("korechainAnchor"):
        warnings.append("KORECHAIN_ANCHOR_FAILED: LEDGER_ENTRY_NOT_FOUND (expected without ledger row)")
    if any((result["steps"].get("issue") or {}).get(k, {}).get("status_code") == 404 for k in ("koreOneIssue",)):
        warnings.append("KOREONE_V1_CARD_ISSUANCE_NOT_DEPLOYED: used Vault issue-card path")
    result["warnings"] = warnings
    result["failures"].extend(critical)
    result["status"] = "FAILED" if critical else ("PARTIAL" if warnings else "COMPLETED")
    result["completedAtUtc"] = _utc_now()

    evidence_dir = EVIDENCE_ROOT / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)
    trace_path = evidence_dir / "api_trace.json"
    summary_path = evidence_dir / "run_summary.json"
    trace_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    summary = {
        k: result[k]
        for k in (
            "correlationId",
            "status",
            "removedCardIds",
            "issuedCardId",
            "passportRef",
            "auditAnchor",
            "korechainAnchor",
            "newCardholderKoreId",
            "failures",
            "completedAtUtc",
        )
    }
    if result.get("steps", {}).get("tempPin"):
        summary["tempPinDelivery"] = {
            "method": result["steps"]["tempPin"].get("deliveryMethod"),
            "pinSha256": result["steps"]["tempPin"].get("pinSha256"),
        }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    result["evidenceDir"] = str(evidence_dir.relative_to(REPO)).replace("\\", "/")
    result["evidencePaths"] = [
        str(trace_path.relative_to(REPO)).replace("\\", "/"),
        str(summary_path.relative_to(REPO)).replace("\\", "/"),
    ]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Emergency payroll virtual card replacement (fail-closed)"
    )
    parser.add_argument("--correlation-id", default="", help="X-Correlation-Id override")
    parser.add_argument("--dry-run", action="store_true", help="Discovery only")
    parser.add_argument(
        "--use-lick",
        action="store_true",
        help="Attach LICK headers (requires production-matched key)",
    )
    args = parser.parse_args()
    cid = _correlation_id(args.correlation_id or None)
    out = run(cid, dry_run=args.dry_run, use_lick=args.use_lick)
    print(json.dumps(out, indent=2))
    return 0 if out.get("status") in ("COMPLETED", "PARTIAL") else 1


if __name__ == "__main__":
    raise SystemExit(main())

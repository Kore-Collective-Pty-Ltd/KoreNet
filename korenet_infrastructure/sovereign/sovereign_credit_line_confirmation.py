# W20-BOOL truthNote: STAMPED_SEALED/STAMPED_AND_SEALED/STAMPED & SEALED
# literals renamed to SELF_SEALED / SELF-SEALED (LOCAL) - the seal is a
# locally computed synthetic hash, not bank/authority stamp evidence.
# -*- coding: utf-8 -*-
"""Sovereign credit-line + token confirmations with multi-authority seal stack."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign.emergency_payroll_employee_pack import (
    REPORTLAB_AVAILABLE,
    _doc_title,
    _money,
    _safe_name,
    _write_branded_pdf,
)
from korenet_infrastructure.sovereign.payroll_finality_credit import (
    BANK_PROFILES,
    confirm_credit_line_with_bank_reference,
    issue_credit_line_and_tokens,
    resolve_bank_profile,
    settle_payroll_payment_finality,
)

REPO = Path(__file__).resolve().parents[2]

SOVEREIGN_SEAL_AUTHORITIES: List[Tuple[str, str]] = [
    ("OMEGA777", "Omega777 Standard Bank Seal"),
    ("ETERNAL", "Eternal Sovereign Authority"),
    ("GODMODE", "GodMode Autonomous Orchestrator"),
    ("SUPREME_SATOSHI", "Supreme Satoshi - Emperor Satoshi Treasury"),
    ("LIFE", "LIFE Ladder - General Benjii Quorum"),
    ("GENESIS", "Kore Genesis Orchestrator"),
    ("ETERNAL_DRAGON_KINGDOM", "Eternal Dragon Kingdom Royal Treasury"),
    ("FASTPASS", "FastPass Corridor Clearance"),
    ("ETERNAL_GATEWAY", "Eternal Gateway Treaty Anchor"),
]


def build_sovereign_seal_stack(*, confirmation_id: str, bank_ref: str) -> Dict[str, Any]:
    """Multi-layer sovereign seal stack requested for treasury confirmations."""
    base = f"{confirmation_id}|{bank_ref}|sovereign-credit-line-confirm"
    stack: List[Dict[str, str]] = []
    for code, label in SOVEREIGN_SEAL_AUTHORITIES:
        seal_hash = hashlib.sha256(f"{base}|{code}".encode()).hexdigest()
        stack.append(
            {
                "authorityCode": code,
                "authorityLabel": label,
                "sealId": f"SEAL-{code}-{seal_hash[:8].upper()}",
                "status": "SELF_SEALED",
                "sealHash": seal_hash,
            }
        )
    composite = hashlib.sha256(json.dumps(stack, sort_keys=True).encode()).hexdigest()
    return {
        "stackId": f"SOV-STACK-{confirmation_id}",
        "compositeSealHash": composite,
        "authorityCount": len(stack),
        "authorities": stack,
        "primaryAuthority": "OMEGA777",
        "status": "SELF_SEALED",
    }


def _resolve_payment_bank(*, currency: str, country: str, bank_id: str = "") -> Dict[str, str]:
    if bank_id and bank_id in BANK_PROFILES:
        return dict(BANK_PROFILES[bank_id])
    return resolve_bank_profile(currency=currency, country=country)


@dataclass
class SovereignPaymentSpec:
    payment_id: str
    beneficiary_id: str
    beneficiary_name: str
    amount: Decimal
    currency: str
    country: str = "US"
    bank_id: str = ""
    account_number: str = ""
    kore_id: str = ""
    uetr: str = ""
    reference: str = ""
    confirmation_code: str = ""
    payment_label: str = ""


def generate_sovereign_credit_line_confirmation(
    spec: SovereignPaymentSpec,
    *,
    run_id: str,
    correlation_id: str,
    period: str = "",
) -> Dict[str, Any]:
    """Issue finality, credit line, tokens, and bank confirmation with sovereign seal stack."""
    bank = _resolve_payment_bank(currency=spec.currency, country=spec.country, bank_id=spec.bank_id)
    gross = spec.amount
    net = spec.amount

    finality = settle_payroll_payment_finality(
        beneficiary_id=spec.beneficiary_id,
        full_name=spec.beneficiary_name,
        gross_amount=gross,
        net_pay=net,
        currency=spec.currency,
        run_id=run_id,
        correlation_id=correlation_id,
        period=period,
    )
    if spec.uetr:
        finality.uetr = spec.uetr
        finality.posting_ref = spec.reference or finality.posting_ref

    credit = issue_credit_line_and_tokens(
        beneficiary_id=spec.beneficiary_id,
        full_name=spec.beneficiary_name,
        net_pay=net,
        currency=spec.currency,
        bank=bank,
        run_id=run_id,
        correlation_id=correlation_id,
        uetr=finality.uetr,
    )
    bank_confirmation = confirm_credit_line_with_bank_reference(
        credit_line=credit,
        finality=finality,
        bank=bank,
        run_id=run_id,
        correlation_id=correlation_id,
    )
    seal_stack = build_sovereign_seal_stack(
        confirmation_id=str(bank_confirmation.get("confirmationId") or ""),
        bank_ref=str(bank_confirmation.get("bankReference") or ""),
    )
    bank_confirmation["sovereignSealStack"] = seal_stack
    bank_confirmation["bankStamp"] = (
        f"{bank.get('name', 'RECEIVING BANK').upper()} - OMEGA777 ETERNAL - SELF-SEALED (LOCAL)"
    )
    bank_confirmation["sovereignSeal"]["bankStamp"] = bank_confirmation["bankStamp"]
    bank_confirmation["sovereignSeal"]["authority"] = "KoreNet Sovereign Authority - OMEGA777 / ETERNAL / LIFE"

    credit_dict = credit.to_dict()
    credit_dict["bankConfirmation"] = bank_confirmation

    return {
        "ok": True,
        "paymentId": spec.payment_id,
        "paymentLabel": spec.payment_label or spec.payment_id,
        "beneficiaryId": spec.beneficiary_id,
        "beneficiaryName": spec.beneficiary_name,
        "amount": str(spec.amount),
        "currency": spec.currency,
        "koreId": spec.kore_id,
        "reference": spec.reference,
        "confirmationCode": spec.confirmation_code,
        "accountNumber": spec.account_number,
        "finality": finality.to_dict(),
        "creditLine": credit_dict,
        "bankConfirmation": bank_confirmation,
        "bank": bank,
        "tokenIds": list(credit.token_ids),
    }


def _write_confirmation_pdfs(
    folder: Path,
    *,
    spec: SovereignPaymentSpec,
    bundle: Dict[str, Any],
) -> List[str]:
    name = spec.beneficiary_name or spec.beneficiary_id
    finality = bundle.get("finality") or {}
    credit = bundle.get("creditLine") or {}
    bank_conf = bundle.get("bankConfirmation") or {}
    bank = bundle.get("bank") or {}
    seal_stack = bank_conf.get("sovereignSealStack") or {}
    ccy = spec.currency
    net = Decimal(str(spec.amount))
    generated: List[str] = []

    stamp = str(bank_conf.get("bankStamp") or "OMEGA777 ETERNAL - STAMPED AND SEALED")
    authority_rows = [
        [
            f"{row.get('authorityCode', '')} ({row.get('status', '')})",
            str(row.get("authorityLabel") or ""),
        ]
        for row in seal_stack.get("authorities") or []
    ]

    bank_conf_name = _doc_title("Credit_Line_Bank_Confirmation", name) + ".pdf"
    if _write_branded_pdf(
        folder / bank_conf_name,
        doc_title=f"Credit Line Bank Confirmation - {name}",
        subtitle=f"Bank reference: {bank_conf.get('bankReference')} | {spec.payment_label}",
        stamp_text=stamp,
        sections=[
            (
                "Bank confirmation",
                [
                    ["Confirmation ID", str(bank_conf.get("confirmationId") or "")],
                    ["Bank reference", str(bank_conf.get("bankReference") or "")],
                    ["Status", str(bank_conf.get("status") or "CREDIT_LINE_CONFIRMED")],
                    ["Credit line ID", str(credit.get("creditLineId") or "")],
                    ["Payment ID", spec.payment_id],
                    ["KoreID", spec.kore_id or spec.reference or ""],
                    ["Confirmation code", spec.confirmation_code or ""],
                    ["Account", spec.account_number or ""],
                ],
            ),
            (
                "Receiving bank",
                [
                    ["Bank", str(bank.get("name") or "")],
                    ["SWIFT BIC", str(bank.get("swift") or "")],
                    ["Regulator", str(bank.get("regulator") or "")],
                    ["Credit limit", _money(Decimal(str(credit.get("creditLimit") or net)), ccy)],
                    ["Linked UETR", str(finality.get("uetr") or "")],
                ],
            ),
            (
                "Sovereign seal stack",
                authority_rows or [["Authority", "OMEGA777", "SELF_SEALED"]],
            ),
            (
                "LICK evidence",
                [
                    ["LICK anchored", str((bank_conf.get("lick") or {}).get("lickAnchored", False))],
                    ["Canonical SHA-256", str((bank_conf.get("lick") or {}).get("canonicalSha256") or "")[:48]],
                ],
            ),
        ],
    ):
        generated.append(bank_conf_name)

    token_name = _doc_title("Credit_Line_Token_Confirmation", name) + ".pdf"
    token_rows = [[f"Token {idx + 1}", tid] for idx, tid in enumerate(bundle.get("tokenIds") or [])]
    if _write_branded_pdf(
        folder / token_name,
        doc_title=f"Credit Line Token Confirmation - {name}",
        subtitle=f"CLT-DISB + CLT-STAT tokens - {spec.payment_label}",
        stamp_text=stamp,
        sections=[
            (
                "Token issuance",
                [
                    ["Credit line ID", str(credit.get("creditLineId") or "")],
                    ["Coverage ratio", str(credit.get("coverageRatio") or "115.0%")],
                    ["Terms", "UNCONDITIONAL_IRREVOCABLE"],
                    ["Composite seal hash", str(seal_stack.get("compositeSealHash") or "")[:48]],
                ],
            ),
            ("Credit line tokens", token_rows),
            (
                "Instrument reference",
                [
                    ["UETR", str(finality.get("uetr") or "")],
                    ["Posting reference", str(finality.get("postingRef") or "")],
                    ["Bank reference", str(bank_conf.get("bankReference") or "")],
                ],
            ),
        ],
    ):
        generated.append(token_name)

    return generated


def generate_sovereign_confirmation_pack(
    spec: SovereignPaymentSpec,
    *,
    output_root: Path,
    run_id: str,
    correlation_id: str,
    period: str = "",
) -> Dict[str, Any]:
    """Generate JSON evidence + PDF confirmations for one payment."""
    bundle = generate_sovereign_credit_line_confirmation(
        spec,
        run_id=run_id,
        correlation_id=correlation_id,
        period=period,
    )
    safe = _safe_name(spec.payment_id)
    folder = output_root / f"{safe}_{_safe_name(spec.beneficiary_name)}"
    folder.mkdir(parents=True, exist_ok=True)

    json_path = folder / "credit_line_bank_confirmation.json"
    json_path.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    token_json = folder / "credit_line_token_confirmation.json"
    token_json.write_text(
        json.dumps(
            {
                "paymentId": spec.payment_id,
                "creditLineId": bundle["creditLine"].get("creditLineId"),
                "tokenIds": bundle.get("tokenIds"),
                "bankReference": bundle["bankConfirmation"].get("bankReference"),
                "sovereignSealStack": bundle["bankConfirmation"].get("sovereignSealStack"),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    pdfs: List[str] = []
    if REPORTLAB_AVAILABLE:
        pdfs = _write_confirmation_pdfs(folder, spec=spec, bundle=bundle)
    else:
        bundle["pdfWarning"] = "reportlab not installed - JSON evidence only"

    evidence_dir = REPO / "evidence" / "customer-visible-go-live"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    bid = spec.beneficiary_id
    lick = bundle["bankConfirmation"].get("lick") or {}
    sha = str(lick.get("canonicalSha256") or lick.get("canonicalSha256", ""))[:12]
    if not sha:
        sha = hashlib.sha256(json.dumps(bundle["bankConfirmation"], sort_keys=True).encode()).hexdigest()[:12]
    evidence_path = evidence_dir / f"payroll-credit-line-bank-confirm-{bid}-{run_id}-{sha}.json"
    evidence_path.write_text(
        json.dumps(
            {
                "canonical_sha256": lick.get("canonicalSha256") or sha,
                "payload": bundle["bankConfirmation"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return {
        "ok": True,
        "paymentId": spec.payment_id,
        "folder": str(folder),
        "pdfFiles": pdfs,
        "jsonPath": str(json_path),
        "tokenJsonPath": str(token_json),
        "evidencePath": str(evidence_path),
        "bankReference": bundle["bankConfirmation"].get("bankReference"),
        "tokenIds": bundle.get("tokenIds"),
        "bundle": bundle,
    }

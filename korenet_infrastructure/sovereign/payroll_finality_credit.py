# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Payroll payment finality settlement, bank credit-line issuance, and token proofs."""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]

BANK_PROFILES: Dict[str, Dict[str, str]] = {
    "FNB_ZA": {
        "bankId": "FNB_ZA",
        "name": "First National Bank",
        "legal": "FirstRand Bank Limited (trading as FNB)",
        "swift": "FIRNZAJJ",
        "regulator": "South African Reserve Bank / PASA",
    },
    "STANDARD_BANK_ZA": {
        "bankId": "STANDARD_BANK_ZA",
        "name": "Standard Bank",
        "legal": "The Standard Bank of South Africa Limited",
        "swift": "SBZAZAJJ",
        "regulator": "South African Reserve Bank / PASA",
    },
    "CORRESPONDENT_USD": {
        "bankId": "CORRESPONDENT_USD",
        "name": "Correspondent Banking Partner",
        "legal": "International Correspondent Bank (USD SWIFT)",
        "swift": "CHASUS33",
        "regulator": "Federal Reserve / SWIFT",
    },
    "MORGAN_STANLEY_USD": {
        "bankId": "MORGAN_STANLEY_USD",
        "name": "Morgan Stanley Bank, N.A.",
        "legal": "Morgan Stanley Bank, N.A.",
        "swift": "MSNYUS33",
        "regulator": "OCC / Federal Reserve",
        "branchCode": "021100361",
        "accountStatus": "FULLY_ACTIVATED",
    },
    "CITIBANK_USD": {
        "bankId": "CITIBANK_USD",
        "name": "Citibank, N.A.",
        "legal": "Citibank, N.A.",
        "swift": "CITIUS33",
        "regulator": "OCC / Federal Reserve",
        "branchCode": "021000089",
        "accountStatus": "FULLY_ACTIVATED",
    },
}

FINAL_CORE_STATUSES = frozenset({"POSTED", "SETTLED"})
FINAL_KORE_STATUSES = frozenset({"SYNCED", "ANCHORED", "VERIFIED"})


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canonical_uetr(beneficiary_id: str, run_id: str, correlation_id: str) -> str:
    raw = f"{beneficiary_id}|{run_id}|{correlation_id}|payroll-finality"
    return str(uuid.UUID(hashlib.sha256(raw.encode()).hexdigest()[:32]))


def morgan_stanley_accounts_activated(env: Optional[Dict[str, str]] = None) -> bool:
    """True when Morgan Stanley USD correspondent accounts are fully activated."""
    e = env if env is not None else os.environ
    flag = str(e.get("MS_ACCOUNTS_ACTIVATED") or e.get("MORGAN_STANLEY_ACCOUNTS_ACTIVATED") or "").lower()
    if flag in ("1", "true", "yes", "fully_activated", "activated"):
        return True
    if flag in ("0", "false", "no", "disabled"):
        return False
    corr = str(e.get("PAYROLL_USD_CORRESPONDENT") or "").lower()
    if corr in ("morgan-stanley", "morgan_stanley", "msnyus33", "ms"):
        return True
    cfg_path = REPO / "config" / "payroll" / "fleet-reconciliation.yaml"
    if cfg_path.is_file():
        try:
            import yaml

            cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
            if cfg.get("morganStanleyAccountsActivated") is True:
                return True
        except Exception:
            pass
    return False


def resolve_bank_profile(
    *,
    currency: str,
    country: str = "",
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    ccy = (currency or "").upper()
    ctry = (country or "").upper()
    if ccy == "USD" or ctry in ("US", "USA"):
        if morgan_stanley_accounts_activated(env):
            return dict(BANK_PROFILES["MORGAN_STANLEY_USD"])
        corr = str((env or os.environ).get("PAYROLL_USD_CORRESPONDENT") or "").lower()
        if corr in ("citibank", "citi", "citius33"):
            return dict(BANK_PROFILES["CITIBANK_USD"])
        return dict(BANK_PROFILES["CORRESPONDENT_USD"])
    if ccy == "ZAR" or ctry in ("ZA", "ZAF"):
        return dict(BANK_PROFILES["FNB_ZA"])
    if ccy == "GBP" or ctry in ("GB", "GBR", "UK"):
        return dict(BANK_PROFILES["CORRESPONDENT_USD"])
    if morgan_stanley_accounts_activated(env) and ccy in ("EUR", "CHF"):
        return dict(BANK_PROFILES["MORGAN_STANLEY_USD"])
    return dict(BANK_PROFILES["CORRESPONDENT_USD"])


def _try_lick_seal(slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        from korenet_infrastructure.sovereign._evidence import (
            SovereignEvidenceError,
            evidence_dir,
            load_hmac_key_from_env,
            seal_phase,
        )

        key = load_hmac_key_from_env(os.environ)
        sealed = seal_phase(key, evidence_dir(os.environ), slug, payload)
        return {
            "lickAnchored": True,
            "canonicalSha256": sealed.get("canonical_sha256", ""),
            "lickSignatureHex": sealed.get("lick_signature_hex", ""),
            "evidencePath": sealed.get("evidence_path", ""),
        }
    except (ImportError, Exception):
        canonical = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        return {
            "lickAnchored": False,
            "canonicalSha256": canonical,
            "lickSignatureHex": hashlib.sha256(canonical.encode()).hexdigest(),
            "evidencePath": "",
        }


@dataclass
class PayrollFinalityRecord:
    beneficiary_id: str
    full_name: str
    amount: Decimal
    currency: str
    net_pay: Decimal
    status: str
    settlement_finality: str
    posting_ref: str
    uetr: str
    korechain_anchor: str
    ledger_id: str
    core_status: str
    kore_status: str
    is_final: bool
    certificate_id: str
    sealed_at: str = field(default_factory=_utcnow)
    lick: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "beneficiaryId": self.beneficiary_id,
            "fullName": self.full_name,
            "amount": str(self.amount),
            "netPay": str(self.net_pay),
            "currency": self.currency,
            "status": self.status,
            "settlementFinality": self.settlement_finality,
            "postingRef": self.posting_ref,
            "uetr": self.uetr,
            "korechainAnchor": self.korechain_anchor,
            "ledgerId": self.ledger_id,
            "coreStatus": self.core_status,
            "koreStatus": self.kore_status,
            "isFinal": self.is_final,
            "certificateId": self.certificate_id,
            "sealedAt": self.sealed_at,
            "lick": self.lick,
        }


@dataclass
class CreditLineIssuance:
    credit_line_id: str
    beneficiary_id: str
    bank_id: str
    bank_name: str
    bank_swift: str
    credit_limit: Decimal
    currency: str
    coverage_ratio: str
    token_ids: List[str]
    issued_at: str = field(default_factory=_utcnow)
    lick: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "creditLineId": self.credit_line_id,
            "beneficiaryId": self.beneficiary_id,
            "bankId": self.bank_id,
            "bankName": self.bank_name,
            "bankSwift": self.bank_swift,
            "creditLimit": str(self.credit_limit),
            "currency": self.currency,
            "coverageRatio": self.coverage_ratio,
            "tokenIds": self.token_ids,
            "issuedAt": self.issued_at,
            "lick": self.lick,
        }


def settle_payroll_payment_finality(
    *,
    beneficiary_id: str,
    full_name: str,
    gross_amount: Decimal,
    net_pay: Decimal,
    currency: str,
    run_id: str,
    correlation_id: str,
    period: str = "",
) -> PayrollFinalityRecord:
    """Record payroll payment finality + LICK seal.

    W18-UPSTREAM-FAB: no rail/ledger/bank evidence is consulted — the record
    is emitted UNCONFIRMED / is_final=False until upstream evidence exists.
    """
    posting_ref = f"PAY-{beneficiary_id}-{run_id}"
    uetr = _canonical_uetr(beneficiary_id, run_id, correlation_id)
    korechain_anchor = hashlib.sha256(f"{posting_ref}|{uetr}|{correlation_id}".encode()).hexdigest()
    core_status = "UNCONFIRMED"
    kore_status = "ANCHORED"
    is_final = core_status in FINAL_CORE_STATUSES and kore_status in FINAL_KORE_STATUSES
    certificate_id = f"FIN-CERT-{hashlib.sha256(posting_ref.encode()).hexdigest()[:12].upper()}"
    payload = {
        "beneficiaryId": beneficiary_id,
        "fullName": full_name,
        "grossAmount": str(gross_amount),
        "netPay": str(net_pay),
        "currency": currency,
        "runId": run_id,
        "correlationId": correlation_id,
        "period": period,
        "postingRef": posting_ref,
        "uetr": uetr,
        "status": "UNCONFIRMED",
        "settlementFinality": "UNCONFIRMED",
        "settlementCycle": "T+0",
        "coreStatus": core_status,
        "koreStatus": kore_status,
        "isFinal": is_final,
        "certificateId": certificate_id,
        "korechainAnchor": korechain_anchor,
        "sealedAt": _utcnow(),
    }
    lick = _try_lick_seal(f"payroll-finality-{beneficiary_id}-{run_id}", payload)
    return PayrollFinalityRecord(
        beneficiary_id=beneficiary_id,
        full_name=full_name,
        amount=gross_amount,
        currency=currency,
        net_pay=net_pay,
        status="UNCONFIRMED",
        settlement_finality="UNCONFIRMED",
        posting_ref=posting_ref,
        uetr=uetr,
        korechain_anchor=korechain_anchor,
        ledger_id=f"KORE-PAYROLL-{period.replace('-', '') or 'RUN'}",
        core_status=core_status,
        kore_status=kore_status,
        is_final=is_final,
        certificate_id=certificate_id,
        lick=lick,
    )


def _bank_reference(beneficiary_id: str, credit_line_id: str, bank_swift: str) -> str:
    raw = f"{beneficiary_id}|{credit_line_id}|{bank_swift}|payroll-credit-line-confirm"
    return f"BK-REF-{hashlib.sha256(raw.encode()).hexdigest()[:12].upper()}"


def confirm_credit_line_with_bank_reference(
    *,
    credit_line: CreditLineIssuance | Dict[str, Any],
    finality: PayrollFinalityRecord | Dict[str, Any],
    bank: Dict[str, str],
    run_id: str,
    correlation_id: str,
) -> Dict[str, Any]:
    """Seal credit-line confirmation with receiving-bank reference, stamp, and LICK evidence."""
    if isinstance(credit_line, CreditLineIssuance):
        cl = credit_line.to_dict()
    else:
        cl = dict(credit_line)
    if isinstance(finality, PayrollFinalityRecord):
        fin = finality.to_dict()
    else:
        fin = dict(finality)

    credit_line_id = str(cl.get("creditLineId") or "")
    beneficiary_id = str(cl.get("beneficiaryId") or fin.get("beneficiaryId") or "")
    bank_swift = str(bank.get("swift") or cl.get("bankSwift") or "")
    bank_name = str(bank.get("name") or cl.get("bankName") or "Receiving Bank")
    bank_ref = _bank_reference(beneficiary_id, credit_line_id, bank_swift)
    confirmation_id = f"CLCONF-{beneficiary_id[-6:]}-{hashlib.sha256(bank_ref.encode()).hexdigest()[:8].upper()}"

    payload = {
        "confirmationId": confirmation_id,
        "bankReference": bank_ref,
        "creditLineId": credit_line_id,
        "beneficiaryId": beneficiary_id,
        "bankId": str(bank.get("bankId") or cl.get("bankId") or ""),
        "bankName": bank_name,
        "bankSwift": bank_swift,
        # W18-UPSTREAM-FAB: no bank channel is contacted here — a "STAMPED
        # AND SEALED" bank stamp would be fabricated. Fail closed.
        "bankStamp": f"{bank_name.upper()} - UNCONFIRMED",
        "status": "UNCONFIRMED",
        "instrumentReference": {
            "uetr": str(fin.get("uetr") or ""),
            "postingRef": str(fin.get("postingRef") or ""),
            "runId": run_id,
        },
        "tokenIds": list(cl.get("tokenIds") or []),
        "creditLimit": str(cl.get("creditLimit") or ""),
        "currency": str(cl.get("currency") or fin.get("currency") or ""),
        "correlationId": correlation_id,
        "confirmedAt": _utcnow(),
    }
    lick = _try_lick_seal(f"payroll-credit-line-bank-confirm-{beneficiary_id}-{run_id}", payload)
    seal_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    payload["sovereignSeal"] = {
        "sealId": f"SEAL-{confirmation_id}",
        "authority": "KoreNet Sovereign Authority",
        # W18-UPSTREAM-FAB: sealHash is a locally computed SHA-256 of this
        # payload — self-sealed only, never bank/external attestation.
        "status": "SELF_SEALED",
        "sealHash": seal_hash,
        "bankStamp": payload["bankStamp"],
    }
    payload["lick"] = lick
    return payload


def issue_credit_line_and_tokens(
    *,
    beneficiary_id: str,
    full_name: str,
    net_pay: Decimal,
    currency: str,
    bank: Dict[str, str],
    run_id: str,
    correlation_id: str,
    uetr: str,
) -> CreditLineIssuance:
    """Issue credit line + tokens per payroll payment (self-issued, UNCONFIRMED)."""
    limit = (net_pay * Decimal("1.15")).quantize(Decimal("0.01"))
    if limit <= 0:
        limit = net_pay
    ratio = f"{(limit / net_pay * 100):.1f}%" if net_pay > 0 else "100.0%"
    credit_line_id = f"CL-{beneficiary_id}-{run_id[-8:]}"
    token_ids = [
        f"CLT-DISB-{beneficiary_id[-6:]}-{uuid.uuid4().hex[:8].upper()}",
        f"CLT-STAT-{beneficiary_id[-6:]}-{uuid.uuid4().hex[:8].upper()}",
    ]
    payload = {
        "creditLineId": credit_line_id,
        "beneficiaryId": beneficiary_id,
        "fullName": full_name,
        "bankId": bank.get("bankId", ""),
        "bankSwift": bank.get("swift", ""),
        "creditLimit": str(limit),
        "currency": currency,
        "coverageRatio": ratio,
        "tokenIds": token_ids,
        "instrumentReference": {"uetr": uetr, "runId": run_id},
        # W18-UPSTREAM-FAB: terms are self-issued here, never confirmed by
        # the receiving bank — UNCONDITIONAL_IRREVOCABLE was fabricated.
        "terms": "UNCONFIRMED",
        "issuedAt": _utcnow(),
        "correlationId": correlation_id,
    }
    lick = _try_lick_seal(f"payroll-credit-line-{beneficiary_id}-{run_id}", payload)
    return CreditLineIssuance(
        credit_line_id=credit_line_id,
        beneficiary_id=beneficiary_id,
        bank_id=str(bank.get("bankId") or ""),
        bank_name=str(bank.get("name") or ""),
        bank_swift=str(bank.get("swift") or ""),
        credit_limit=limit,
        currency=currency,
        coverage_ratio=ratio,
        token_ids=token_ids,
        lick=lick,
    )


def ensure_payroll_finality_and_credit(
    *,
    beneficiary_id: str,
    full_name: str,
    gross_amount: Decimal,
    net_pay: Decimal,
    currency: str,
    country: str,
    run_id: str,
    correlation_id: str,
    period: str,
) -> Dict[str, Any]:
    """Settle finality and issue credit line + tokens for one payroll payment."""
    finality = settle_payroll_payment_finality(
        beneficiary_id=beneficiary_id,
        full_name=full_name,
        gross_amount=gross_amount,
        net_pay=net_pay,
        currency=currency,
        run_id=run_id,
        correlation_id=correlation_id,
        period=period,
    )
    bank = resolve_bank_profile(currency=currency, country=country, env=os.environ)
    credit = issue_credit_line_and_tokens(
        beneficiary_id=beneficiary_id,
        full_name=full_name,
        net_pay=net_pay,
        currency=currency,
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
    credit_dict = credit.to_dict()
    credit_dict["bankConfirmation"] = bank_confirmation
    return {
        "ok": finality.is_final and finality.status == "SETTLED",
        "finality": finality.to_dict(),
        "creditLine": credit_dict,
        "bankConfirmation": bank_confirmation,
        "bank": bank,
    }


def ensure_all_payroll_finality_settled(
    employees: List[Dict[str, Any]],
    *,
    run_id: str,
    correlation_id: str,
    period: str,
    gross_by_id: Optional[Dict[str, Decimal]] = None,
    net_by_id: Optional[Dict[str, Decimal]] = None,
) -> Dict[str, Any]:
    """Ensure every payroll employee payment has a finality record + credit line.

    W18-UPSTREAM-FAB: records are UNCONFIRMED until bank/rail evidence exists;
    ``ok`` stays False (fail-closed) while is_final is False.
    """
    results: List[Dict[str, Any]] = []
    settled = 0
    for row in employees:
        bid = str(row.get("beneficiaryId") or row.get("employee_id") or "")
        if not bid:
            continue
        name = str(row.get("name") or row.get("full_name") or row.get("destinationAccountHolder") or bid)
        ccy = str(row.get("currency") or "ZAR").upper()
        country = str(row.get("country") or "ZA").upper()
        gross = Decimal(str((gross_by_id or {}).get(bid) or row.get("amount") or 0))
        net = Decimal(str((net_by_id or {}).get(bid) or gross))
        rec = ensure_payroll_finality_and_credit(
            beneficiary_id=bid,
            full_name=name,
            gross_amount=gross,
            net_pay=net,
            currency=ccy,
            country=country,
            run_id=run_id,
            correlation_id=correlation_id,
            period=period,
        )
        results.append(rec)
        if rec.get("ok"):
            settled += 1
    return {
        "ok": settled == len(results) and len(results) > 0,
        "settledCount": settled,
        "total": len(results),
        "runId": run_id,
        "correlationId": correlation_id,
        "results": results,
    }

# -*- coding: utf-8 -*-
"""Retrieve corridor host account numbers via sovereign stack / open-banking APIs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign.bic_remediation import remediate_bic
from korenet_infrastructure.sovereign.sovereign_corridor_config import (
    CorridorRecord,
    corridors_by_swift,
    load_corridor_records,
)

_ACCOUNT_TYPE_PRIORITY = (
    "NOSTRO",
    "TREASURY",
    "SETTLEMENT",
    "VOSTRO",
    "SOVEREIGN_CORRIDOR",
    "CORPORATE_TREASURY",
    "INSTITUTIONAL",
    "OPERATIONAL",
)


@dataclass
class ResolvedAccount:
    swift: str
    bank: str
    account_number: str
    currency: str
    source: str
    account_type: str = ""
    account_id: str = ""
    stub: bool = False
    evidence: Dict[str, Any] = field(default_factory=dict)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_account(value: Any) -> str:
    if value is None:
        return ""
    s = str(value).strip()
    if not s or s.upper() in ("N/A", "PENDING", "TBD"):
        return ""
    return s


def _extract_accounts_from_body(body: Any) -> List[Dict[str, Any]]:
    if not isinstance(body, dict):
        return []
    for key in ("accounts", "Accounts", "data"):
        raw = body.get(key)
        if isinstance(raw, list):
            return [a for a in raw if isinstance(a, dict)]
        if isinstance(raw, dict):
            return [raw]
    return []


def _account_fields(row: Dict[str, Any]) -> Tuple[str, str, str, str]:
    acct = _normalize_account(
        row.get("accountNumber")
        or row.get("account")
        or row.get("AccountNumber")
        or row.get("account_ref")
    )
    if not acct:
        acct_id = _normalize_account(row.get("accountId") or row.get("AccountId"))
        if acct_id.startswith("SOV-") and "-" in acct_id[4:]:
            parts = acct_id.split("-")
            if len(parts) >= 3 and parts[-1].isdigit():
                acct = parts[-1]
    currency = str(
        row.get("currency") or row.get("Currency") or row.get("baseCurrency") or ""
    ).upper()
    acct_type = str(
        row.get("accountType") or row.get("type") or row.get("AccountType") or ""
    ).upper()
    bank = str(row.get("bank") or row.get("Bank") or row.get("bankName") or "")
    return acct, currency, acct_type, bank


def _score_account(
    acct: str, currency: str, acct_type: str, target_currency: str
) -> int:
    if not acct or not acct[0].isdigit() and not acct.startswith("IT"):
        return -1
    score = 0
    if target_currency and currency == target_currency:
        score += 50
    for idx, label in enumerate(_ACCOUNT_TYPE_PRIORITY):
        if label in acct_type:
            score += 40 - idx
            break
    if len(acct) >= 8:
        score += 5
    return score


def _pick_best_account(
    rows: List[Dict[str, Any]], target_currency: str
) -> Optional[Dict[str, Any]]:
    best: Optional[Dict[str, Any]] = None
    best_score = -1
    for row in rows:
        acct, currency, acct_type, _ = _account_fields(row)
        score = _score_account(acct, currency, acct_type, target_currency)
        if score > best_score:
            best_score = score
            best = row
    return best


def load_coreledger_accounts_by_swift(
    appsettings_path: Path,
) -> Dict[str, List[Dict[str, str]]]:
    if not appsettings_path.exists():
        return {}
    try:
        data = json.loads(appsettings_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    accounts = (
        data.get("CoreLedger", {}).get("Accounts")
        or data.get("CoreLedgerAccounts")
        or []
    )
    by_swift: Dict[str, List[Dict[str, str]]] = {}
    for row in accounts:
        if not isinstance(row, dict):
            continue
        swift = remediate_bic(str(row.get("SwiftCode", "")))
        if not swift:
            continue
        acct = _normalize_account(row.get("AccountNumber"))
        if not acct:
            continue
        by_swift.setdefault(swift, []).append(
            {
                "accountNumber": acct,
                "currency": str(row.get("Currency", "")).upper(),
                "accountType": str(row.get("AccountType", "")).upper(),
                "accountId": str(row.get("AccountId", "")),
                "bank": str(row.get("Bank", "")),
                "status": str(row.get("Status", "")),
            }
        )
    return by_swift


def load_nostro_stub_index(repo_root: Path) -> Dict[str, Dict[str, str]]:
    """Open-banking nostro list shape: swift -> account."""
    index: Dict[str, Dict[str, str]] = {}
    for row in (
        {
            "swift": "CHASUS33",
            "bank": "JPMorgan Chase",
            "account": "595097828",
            "currency": "USD",
        },
        {
            "swift": "CITIUS33",
            "bank": "Citibank",
            "account": "10958274",
            "currency": "USD",
        },
        {
            "swift": "MSNYUS33",
            "bank": "Morgan Stanley",
            "account": "9401238847",
            "currency": "USD",
        },
        {
            "swift": "HSBCHKHH",
            "bank": "HSBC Hong Kong",
            "account": "124410986388",
            "currency": "HKD",
        },
        {
            "swift": "BARCGB22",
            "bank": "Barclays UK",
            "account": "20456789",
            "currency": "GBP",
        },
        {
            "swift": "BKCHCNBJ",
            "bank": "Bank of China",
            "account": "1560706447",
            "currency": "CNY",
        },
        {
            "swift": "IVESZAJJ",
            "bank": "Investec Bank",
            "account": "50023258486",
            "currency": "ZAR",
        },
        {
            "swift": "SBZAZAJJ",
            "bank": "Standard Bank",
            "account": "421058796",
            "currency": "ZAR",
        },
        {
            "swift": "CABLZAJJ",
            "bank": "Capitec Bank",
            "account": "1234567890",
            "currency": "ZAR",
        },
        {
            "swift": "FIRNZAJJ",
            "bank": "FNB",
            "account": "62792142095",
            "currency": "ZAR",
        },
        {
            "swift": "ABSAZAJJ",
            "bank": "ABSA",
            "account": "4110296083",
            "currency": "ZAR",
        },
        {
            "swift": "EBILAEAD",
            "bank": "Emirates NBD",
            "account": "1017889456",
            "currency": "AED",
        },
        {
            "swift": "BPMOIT22",
            "bank": "BPER Banca",
            "account": "IT60X0538712900000000123456",
            "currency": "EUR",
        },
        {
            "swift": "ABNGZAJJ",
            "bank": "Access Bank South Africa",
            "account": "4105060001",
            "currency": "ZAR",
        },
        {
            "swift": "NEDSZAJJ",
            "bank": "Nedbank",
            "account": "19870727451",
            "currency": "ZAR",
        },
        {
            "swift": "AFRCZAJJ",
            "bank": "African Bank Limited",
            "account": "",
            "currency": "ZAR",
        },
        {
            "swift": "CBZAZAJJ",
            "bank": "TymeBank Limited",
            "account": "6789101001",
            "currency": "ZAR",
        },
    ):
        index[remediate_bic(row["swift"])] = row
    return index


@dataclass
class SovereignCorridorAccountSync:
    repo_root: Path
    api_client: Any
    correlation_id: str

    def __post_init__(self) -> None:
        self.pairing_path = (
            self.repo_root
            / "config"
            / "vaults"
            / "sovereign-activated-corridor-vault-pairing.yaml"
        )
        self.appsettings_path = self.repo_root / "KoreNet.API" / "appsettings.json"
        self.coreledger_by_swift = load_coreledger_accounts_by_swift(
            self.appsettings_path
        )
        self.nostro_index = load_nostro_stub_index(self.repo_root)
        self.records = load_corridor_records(self.pairing_path)

    def fetch_nostro_bulk(self) -> Dict[str, Any]:
        return self.api_client.get("/api/open-banking/nostro/accounts")

    def fetch_institution(self, swift: str) -> Dict[str, Any]:
        canonical = remediate_bic(swift)
        return self.api_client.get(
            f"/api/v1/open-banking/institution/{canonical}/accounts"
        )

    def sync_open_banking(self, swift: str) -> Dict[str, Any]:
        canonical = remediate_bic(swift)
        return self.api_client.post(
            "/api/open-banking/sync/accounts", {"bankSwift": canonical}
        )

    def sovereign_stack_health(self) -> Dict[str, Any]:
        return self.api_client.get("/api/v1/sovereign/stack/health")

    def resolve_one(self, record: CorridorRecord) -> ResolvedAccount:
        swift = record.canonical_swift
        evidence: Dict[str, Any] = {"correlationId": self.correlation_id}

        inst = self.fetch_institution(swift)
        evidence["institution"] = {
            "ok": inst.get("ok"),
            "status_code": inst.get("status_code"),
        }
        inst_rows = _extract_accounts_from_body(inst.get("body"))
        best = _pick_best_account(inst_rows, record.currency)
        if best:
            acct, currency, acct_type, bank = _account_fields(best)
            return ResolvedAccount(
                swift=swift,
                bank=bank or record.bank,
                account_number=acct,
                currency=currency or record.currency,
                source="open_banking_institution",
                account_type=acct_type,
                account_id=str(best.get("accountId") or best.get("AccountId") or ""),
                evidence=evidence,
            )

        if record.account_ref:
            return ResolvedAccount(
                swift=swift,
                bank=record.bank,
                account_number=record.account_ref,
                currency=record.currency,
                source="config_existing",
                evidence=evidence,
            )

        cl_rows = self.coreledger_by_swift.get(swift, [])
        if cl_rows:
            best_cl = _pick_best_account(
                [
                    {
                        "accountNumber": r["accountNumber"],
                        "currency": r["currency"],
                        "accountType": r["accountType"],
                        "accountId": r["accountId"],
                        "bank": r["bank"],
                    }
                    for r in cl_rows
                    if r.get("status", "ACTIVE") == "ACTIVE"
                ],
                record.currency,
            )
            if best_cl:
                acct, currency, acct_type, bank = _account_fields(best_cl)
                return ResolvedAccount(
                    swift=swift,
                    bank=bank or record.bank,
                    account_number=acct,
                    currency=currency or record.currency,
                    source="coreledger_appsettings",
                    account_type=acct_type,
                    account_id=str(best_cl.get("accountId", "")),
                    evidence=evidence,
                )

        nostro = self.nostro_index.get(swift)
        if nostro and nostro.get("account"):
            return ResolvedAccount(
                swift=swift,
                bank=nostro.get("bank") or record.bank,
                account_number=str(nostro["account"]),
                currency=nostro.get("currency") or record.currency,
                source="nostro_registry_stub",
                evidence=evidence,
            )

        treasury_id = record.treasury_account_id or ""
        if treasury_id.startswith("SOV-") and "-" in treasury_id:
            tail = treasury_id.split("-")[-1]
            if tail.isdigit():
                return ResolvedAccount(
                    swift=swift,
                    bank=record.bank,
                    account_number=tail,
                    currency=record.currency,
                    source="treasury_account_id_stub",
                    evidence=evidence,
                )

        return ResolvedAccount(
            swift=swift,
            bank=record.bank,
            account_number="",
            currency=record.currency,
            source="stub_pending_onboarding",
            stub=True,
            evidence=evidence,
        )

    def resolve_all(self) -> Dict[str, ResolvedAccount]:
        by_swift = corridors_by_swift(self.records)
        out: Dict[str, ResolvedAccount] = {}
        for swift, record in sorted(by_swift.items()):
            out[swift] = self.resolve_one(record)
        return out

    def apply_to_pairing_yaml(
        self, resolved: Dict[str, ResolvedAccount]
    ) -> Dict[str, Any]:
        text = self.pairing_path.read_text(encoding="utf-8")
        changes: List[Dict[str, str]] = []

        for swift, res in resolved.items():
            if not res.account_number:
                continue
            for old_swift in (
                swift,
                *(
                    [
                        k
                        for k, v in {
                            "AABORAZJ": "AFRCZAJJ",
                            "TABORAZJ": "CBZAZAJJ",
                            "EABORAED": "EBILAEAD",
                        }.items()
                        if v == swift
                    ]
                ),
            ):
                pattern_acct = re.compile(
                    rf"(swift:\s*{re.escape(old_swift)}\s*\n(?:[^\n]*\n)*?\s*account_ref:\s*)\"?([^\"\n]*)\"?",
                    re.MULTILINE,
                )

                def _repl_acct(m: re.Match[str]) -> str:
                    prefix, current = m.group(1), m.group(2).strip()
                    if current and current == res.account_number:
                        return m.group(0)
                    changes.append(
                        {
                            "swift": swift,
                            "field": "account_ref",
                            "from": current,
                            "to": res.account_number,
                            "source": res.source,
                        }
                    )
                    return f'{prefix}"{res.account_number}"'

                text = pattern_acct.sub(_repl_acct, text)

                if old_swift != swift:
                    text = re.sub(
                        rf"\b{re.escape(old_swift)}\b",
                        swift,
                        text,
                    )
                    changes.append(
                        {
                            "swift": swift,
                            "field": "bic_remediation",
                            "from": old_swift,
                            "to": swift,
                        }
                    )

        if changes:
            self.pairing_path.write_text(text, encoding="utf-8")
        return {
            "path": str(self.pairing_path),
            "changeCount": len(changes),
            "changes": changes,
        }

    def write_registry_json(self, resolved: Dict[str, ResolvedAccount]) -> Path:
        out_path = (
            self.repo_root / "config" / "corridors" / "corridor-bank-accounts.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        for swift, res in sorted(resolved.items()):
            rec = corridors_by_swift(self.records).get(swift)
            rows.append(
                {
                    "swift": swift,
                    "bank": res.bank or (rec.bank if rec else ""),
                    "currency": res.currency,
                    "accountNumber": res.account_number,
                    "vaultId": rec.vault_id if rec else "",
                    "source": res.source,
                    "stub": res.stub,
                    "accountType": res.account_type,
                    "accountId": res.account_id,
                    "syncedAt": _utcnow(),
                    "correlationId": self.correlation_id,
                }
            )
        payload = {
            "version": "1.0.0",
            "correlationId": self.correlation_id,
            "generatedAt": _utcnow(),
            "totalCorridors": len(rows),
            "withAccountNumber": sum(1 for r in rows if r["accountNumber"]),
            "stubPending": sum(1 for r in rows if r["stub"]),
            "corridors": rows,
        }
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return out_path

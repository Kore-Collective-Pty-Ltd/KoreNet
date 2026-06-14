"""Resolve live unified balances for mesh atlas nodes (per SWIFT + currency)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from korenet_infrastructure.sovereign.corridor_topology_diagram import (
    _find_balance_evidence,
    _fmt_money,
)
from korenet_infrastructure.sovereign.sealed_bank_registry import (
    corridor_activation_rows,
    primary_corridors,
    vault_id_for,
)
from korenet_infrastructure.sovereign.sovereign_corridor_config import CorridorRecord

REPO_ROOT = Path(__file__).resolve().parents[2]


def _balance_from_api_body(body: Any, account_number: str) -> Optional[float]:
    if not isinstance(body, dict):
        return None

    def walk(obj: Any) -> Optional[float]:
        if isinstance(obj, dict):
            acct = str(
                obj.get("accountNumber")
                or obj.get("account_number")
                or obj.get("account")
                or ""
            )
            if account_number and acct == account_number:
                for k in (
                    "unifiedBalance",
                    "availableBalance",
                    "currentBalance",
                    "balance",
                    "ledgerBalance",
                    "totalCapacity",
                ):
                    v = obj.get(k)
                    if v is not None:
                        try:
                            return float(str(v).replace(",", ""))
                        except ValueError:
                            pass
            for v in obj.values():
                found = walk(v)
                if found is not None:
                    return found
        elif isinstance(obj, list):
            for item in obj:
                found = walk(item)
                if found is not None:
                    return found
        return None

    return walk(body)


def resolve_corridor_balance(
    swift: str,
    currency: str,
    account_ref: str,
    *,
    use_live: bool,
    correlation_id: str,
    bank_name: str = "",
) -> Tuple[Optional[float], str]:
    record = CorridorRecord(
        swift=swift.upper(),
        bank=bank_name or swift,
        vault_id=vault_id_for(swift.upper(), currency.upper()),
        currency=currency.upper(),
        account_ref=account_ref,
        liquidity_pool_id="",
        bank_pairing_id="",
        treasury_account_id="",
    )
    account = account_ref
    balance: Optional[float] = None
    source = "config_pairing"

    if not use_live:
        balance = _find_balance_evidence(swift, account)
        if balance is not None:
            source = "evidence"
        return balance, source

    try:
        from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key, tls_verify
        from korenet_infrastructure.sovereign.corridor_account_sync import SovereignCorridorAccountSync

        load_dotenv()
        try_load_production_lick_key()
        api_base = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
        verify = tls_verify()

        class _Client:
            def get(self, path: str, timeout: int = 120) -> Dict[str, Any]:
                import requests

                url = f"{api_base}{path}"
                headers = apply_lick_headers(
                    {
                        "Content-Type": "application/json",
                        "X-Correlation-Id": correlation_id,
                        "X-Sovereign-Stack-Override": "1",
                        "X-KoreNet-Sovereign-Override": "1",
                    },
                    "{}",
                )
                try:
                    resp = requests.get(url, headers=headers, timeout=timeout, verify=verify)
                    body: Any = resp.json() if resp.text.strip() else {}
                    return {"ok": resp.ok, "status_code": resp.status_code, "body": body}
                except Exception as exc:
                    return {"ok": False, "error": str(exc)}

            def post(self, path: str, payload: Dict[str, Any], timeout: int = 120) -> Dict[str, Any]:
                import requests

                url = f"{api_base}{path}"
                raw = json.dumps(payload, separators=(",", ":"))
                headers = apply_lick_headers(
                    {
                        "Content-Type": "application/json",
                        "X-Correlation-Id": correlation_id,
                        "X-Sovereign-Stack-Override": "1",
                    },
                    raw,
                )
                try:
                    resp = requests.post(
                        url, headers=headers, data=raw.encode("utf-8"), timeout=timeout, verify=verify
                    )
                    body: Any = resp.json() if resp.text.strip() else {}
                    return {"ok": resp.ok, "status_code": resp.status_code, "body": body}
                except Exception as exc:
                    return {"ok": False, "error": str(exc)}

        sync = SovereignCorridorAccountSync(REPO_ROOT, _Client(), correlation_id)
        resolved = sync.resolve_one(record)
        if resolved.account_number:
            account = resolved.account_number
            source = resolved.source
        inst = sync.fetch_institution(record.canonical_swift)
        if inst.get("ok"):
            balance = _balance_from_api_body(inst.get("body"), account)
    except Exception:
        pass

    if balance is None and account:
        balance = _find_balance_evidence(swift, account)
        if balance is not None:
            source = f"{source}+evidence"
    return balance, source


def resolve_mesh_balance_map(
    *,
    use_live: bool,
    correlation_id: str,
) -> Dict[Tuple[str, str], Tuple[float, str]]:
    """(swift, currency) -> (balance, source)."""
    primary_by_swift = {str(c.get("swift", "")).upper(): c for c in primary_corridors(sealed_only=True)}
    out: Dict[Tuple[str, str], Tuple[float, str]] = {}
    for row in corridor_activation_rows():
        swift = row["swift"].upper()
        ccy = row["currency"].upper()
        account = row["account"]
        base = primary_by_swift.get(swift, {})
        bank = str(row.get("bank") or base.get("bank") or swift)
        bal, source = resolve_corridor_balance(
            swift, ccy, account, use_live=use_live, correlation_id=correlation_id, bank_name=bank
        )
        if bal is not None:
            out[(swift, ccy)] = (bal, source)
    return out


def format_node_balance_line(
    swift: str,
    currencies: list[str],
    balance_map: Dict[Tuple[str, str], Tuple[float, str]],
    *,
    max_parts: int = 2,
) -> str:
    parts: list[str] = []
    for ccy in sorted(set(currencies)):
        entry = balance_map.get((swift.upper(), ccy.upper()))
        if entry:
            parts.append(_fmt_money(entry[0], ccy))
        if len(parts) >= max_parts:
            break
    return " | ".join(parts)[:32]

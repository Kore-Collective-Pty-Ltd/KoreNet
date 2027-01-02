#!/usr/bin/env python3
"""
Seed ShadowLedgerEntries for universal-ledger blockchain bridge anchor.

Use before anchor when KoreId/UETR/vault rows are missing from Fabric DB.
Safe to re-run (idempotent per KoreId).

Examples:
  python Scripts/seed_shadow_ledger_for_bridge.py --kore-id STANDBANK_ZAR_CORRIDOR
  python Scripts/seed_shadow_ledger_for_bridge.py --batch-standard-corridors --db-only
  python Scripts/seed_shadow_ledger_for_bridge.py --from-evidence --db-only --verify-only
  python Scripts/seed_shadow_ledger_for_bridge.py --api-base https://api.korenet.cloud --kore-id IVESZAJJ_CORRIDOR
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import pathlib as _sqle_plib
import re
import sys
import sys as _sqle_sys
import uuid
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
import requests
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import sql_cmd as _sql_cmd
from _sql_env import sql_connection_string as _sql_connstr
from _sql_env import sql_errors as _sql_errors
from _sql_env import try_sql_connection_string as _sql_connstr_opt

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"

DEFAULT_API_BASE = os.getenv("KORENET_API_BASE", "http://127.0.0.1:8080").rstrip("/")
DB_HOST = os.getenv("KORENET_SQL_HOST", "korenet-sql-san-prod.database.windows.net")
DB_NAME = os.getenv("KORENET_SQL_DATABASE", "korenet_fabric")
DB_USER = os.getenv("KORENET_SQL_USER", "bryanadmin")
DB_PASS = os.getenv("KORENET_SQL_PASSWORD", "")
DB_PORT = int(os.getenv("KORENET_SQL_PORT", "5432"))

# Mirrors Scripts/run_sovereign_stack_global_activations.py::_vault_id + common aliases
STANDARD_CORRIDOR_KORE_IDS: Tuple[str, ...] = (
    "CHASUS33_CORRIDOR",
    "CITIUS33_CORRIDOR",
    "HSBCHKHH_CORRIDOR",
    "BARCGB22_CORRIDOR",
    "BKCHCNBJ_CORRIDOR",
    "IVESZAJJ_CORRIDOR",
    "STANDBANK_ZAR_CORRIDOR",
    "SBZAZAJJ_CORRIDOR",  # alias used in some vault/credit paths
    "CABLZAJJ_CORRIDOR",
    "FIRNZAJJ_CORRIDOR",
    "ABSAZAJJ_CORRIDOR",
    "EABORAED_CORRIDOR",
    "BPMOIT22_CORRIDOR",
    "ABNGZAJJ_CORRIDOR",
    "SOVEREIGN_GLOBAL",
    "TRWIGB22_CORRIDOR",
    "REVOGB21_CORRIDOR",
)

EPR_CARD_REPLACE_KORE_IDS: Tuple[str, ...] = (
    "EPR-INDEPENDENT-9935070B79",
    "EPR-INDEPENDENT-2F2908DC16",
)

FNB_HUB_REFS: Tuple[str, ...] = (
    "FNB-20B-ZAR-POOL",
    "NOSTRO-FNB-ZAR-001",
    "POOL-FIRNZAJJ",
)


def _entry_hash(
    entry_id: str, kore_id: str, amount: float, currency: str, prev: Optional[str]
) -> str:
    created = datetime.now(timezone.utc).isoformat()
    payload = f"{entry_id}:{kore_id}:{amount}:{currency}:CREDIT:{created}:{prev or ''}"
    return sha256(payload.encode("utf-8")).hexdigest()


def _entry_id_for(kore_id: str, uetr: str = "") -> str:
    seed_key = f"{kore_id}|{uetr}"
    return f"ULB-{sha256(seed_key.encode()).hexdigest()[:24]}"


def kore_ids_from_evidence(root: Path = EVIDENCE_ROOT) -> Set[str]:
    """Collect koreIds from evidence files that recorded ledger fail gates."""
    found: Set[str] = set()
    if not root.is_dir():
        return found
    for p in root.rglob("*.json"):
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if (
            "LEDGER_ENTRY_NOT_FOUND" not in text
            and "SHADOW_LEDGER_NOT_FOUND" not in text
        ):
            continue
        for m in re.finditer(r'"koreId"\s*:\s*"([^"]+)"', text):
            v = m.group(1).strip()
            if v:
                found.add(v)
    return found


def resolve_batch_kore_ids(
    *,
    standard: bool,
    from_evidence: bool,
    extra: Iterable[str],
) -> List[str]:
    ids: Set[str] = set()
    if standard:
        ids.update(STANDARD_CORRIDOR_KORE_IDS)
        ids.update(EPR_CARD_REPLACE_KORE_IDS)
        ids.update(FNB_HUB_REFS)
    if from_evidence:
        ids.update(kore_ids_from_evidence())
    for item in extra:
        item = item.strip()
        if item:
            ids.add(item)
    return sorted(ids)


def seed_via_api(
    kore_id: str,
    vault_id: str,
    uetr: str,
    payment_id: str,
    correlation_id: str,
    bearer: str,
    api_base: str,
) -> Dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    body = {
        "correlationId": correlation_id,
        "koreId": kore_id,
        "vaultId": vault_id,
        "uetr": uetr,
        "paymentId": payment_id,
        "ledgerId": "LEDGER-SETTLEMENTS",
        "chainId": "KORECHAIN-MAIN",
    }
    url = f"{api_base}/api/v1/universal-ledger/blockchain-bridge/seed-shadow"
    resp = requests.post(url, headers=headers, json=body, timeout=60)
    try:
        payload = resp.json() if resp.text else {}
    except Exception:
        payload = {"raw": resp.text[:500]}
    return {
        "ok": resp.ok,
        "status": resp.status_code,
        "body": payload,
        "koreId": kore_id,
    }


def verify_shadow_in_db(kore_ids: Iterable[str]) -> Dict[str, Any]:
    if not DB_PASS:
        return {"ok": False, "error": "KORENET_SQL_PASSWORD not set"}
    ids = list(kore_ids)
    if not ids:
        return {"ok": True, "present": [], "missing": []}
    conn = _sql_connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT,
        sslmode="require",
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT "KoreId", "EntryId", "VaultId", "CreatedAt"
                FROM "ShadowLedgerEntries"
                WHERE "KoreId" = ANY(?)
                ORDER BY "KoreId", "CreatedAt" DESC
                """,
                (ids,),
            )
            rows = cur.fetchall()
        by_kore: Dict[str, Dict[str, Any]] = {}
        for kore_id, entry_id, vault_id, created_at in rows:
            if kore_id not in by_kore:
                by_kore[kore_id] = {
                    "koreId": kore_id,
                    "entryId": entry_id,
                    "vaultId": vault_id,
                    "createdAt": created_at.isoformat() if created_at else None,
                }
        present = sorted(by_kore.keys())
        missing = sorted(set(ids) - set(present))
        return {
            "ok": len(missing) == 0,
            "present": present,
            "missing": missing,
            "entries": list(by_kore.values()),
        }
    finally:
        conn.close()


def seed_via_db(
    kore_id: str,
    vault_id: str,
    entry_id: str,
    amount: float,
    currency: str,
    *,
    dry_run: bool = False,
) -> Dict[str, Any]:
    if not DB_PASS:
        return {"ok": False, "error": "KORENET_SQL_PASSWORD not set", "koreId": kore_id}
    if dry_run:
        return {
            "ok": True,
            "dryRun": True,
            "wouldCreate": True,
            "koreId": kore_id,
            "entryId": entry_id,
        }

    conn = _sql_connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT,
        sslmode="require",
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT TOP 1 "EntryId" FROM "ShadowLedgerEntries" WHERE "KoreId" = ? ORDER BY "CreatedAt" DESC ',
                (kore_id,),
            )
            row = cur.fetchone()
            if row:
                return {
                    "ok": True,
                    "created": False,
                    "entryId": row[0],
                    "koreId": kore_id,
                }

            cur.execute(
                'SELECT TOP 1 "EntryHash" FROM "ShadowLedgerEntries" WHERE "KoreId" = ? ORDER BY "CreatedAt" DESC ',
                (kore_id,),
            )
            prev = cur.fetchone()
            prev_hash = prev[0] if prev else None
            created_at = datetime.now(timezone.utc)
            entry_hash = _entry_hash(entry_id, kore_id, amount, currency, prev_hash)
            cur.execute(
                """
                INSERT INTO "ShadowLedgerEntries"
                ("EntryId","KoreId","VaultId","EntryType","Amount","Currency","Direction",
                 "CreatedAt","PreviousEntryHash","EntryHash","BalanceAfter")
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT ("EntryId") DO NOTHING
                """,
                (
                    entry_id,
                    kore_id,
                    vault_id,
                    "BRIDGE_SEED",
                    amount,
                    currency,
                    "CREDIT",
                    created_at,
                    prev_hash,
                    entry_hash,
                    amount,
                ),
            )
            created = cur.rowcount > 0
        conn.commit()
        return {"ok": True, "created": created, "entryId": entry_id, "koreId": kore_id}
    finally:
        conn.close()


def seed_one(
    kore_id: str,
    *,
    vault_id: str,
    uetr: str,
    payment_id: str,
    entry_id: str,
    amount: float,
    currency: str,
    bearer: str,
    db_only: bool,
    dry_run: bool,
    api_base: str,
) -> Dict[str, Any]:
    vault = vault_id or kore_id
    u = uetr or f"ULB-SEED-{uuid.uuid4().hex[:12]}"
    pay = payment_id or f"PAY-SEED-{kore_id[:12]}"
    eid = entry_id or _entry_id_for(kore_id, u)

    if db_only:
        return seed_via_db(kore_id, vault, eid, amount, currency, dry_run=dry_run)
    if dry_run:
        return {"ok": True, "dryRun": True, "koreId": kore_id, "api": api_base}
    return seed_via_api(
        kore_id, vault, u, pay, f"ULB-SEED-{uuid.uuid4().hex[:12]}", bearer, api_base
    )


def run_batch(
    kore_ids: List[str],
    *,
    db_only: bool,
    bearer: str,
    dry_run: bool,
    verify_only: bool,
    api_base: str,
) -> Dict[str, Any]:
    if verify_only:
        verification = verify_shadow_in_db(kore_ids)
        return {
            "mode": "verify-only",
            "koreIdsChecked": len(kore_ids),
            "verification": verification,
            "ok": verification.get("ok", False),
        }

    results: List[Dict[str, Any]] = []
    created = 0
    skipped = 0
    failed = 0

    for kid in kore_ids:
        r = seed_one(
            kid,
            vault_id=kid,
            uetr="",
            payment_id="",
            entry_id="",
            amount=0.0,
            currency="USD",
            bearer=bearer,
            db_only=db_only,
            dry_run=dry_run,
            api_base=api_base,
        )
        results.append(r)
        if not r.get("ok"):
            failed += 1
        elif r.get("created") is True or r.get("wouldCreate"):
            created += 1
        else:
            skipped += 1

    verification = (
        verify_shadow_in_db(kore_ids)
        if DB_PASS and not dry_run
        else {"ok": None, "note": "skipped verify (no pass or dry-run)"}
    )

    return {
        "mode": "batch",
        "dbOnly": db_only,
        "dryRun": dry_run,
        "koreIdsRequested": kore_ids,
        "summary": {
            "total": len(kore_ids),
            "created": created,
            "skippedExisting": skipped,
            "failed": failed,
        },
        "results": results,
        "verification": verification,
        "ok": failed == 0 and (verification.get("ok") is not False),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Seed ShadowLedger for UL blockchain bridge"
    )
    parser.add_argument("--kore-id", default="", help="Single KoreId to seed")
    parser.add_argument("--vault-id", default="")
    parser.add_argument("--uetr", default="")
    parser.add_argument("--payment-id", default="")
    parser.add_argument("--entry-id", default="")
    parser.add_argument("--amount", type=float, default=0.0)
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--api-base", default=DEFAULT_API_BASE)
    parser.add_argument("--bearer", default=os.getenv("KORENET_BEARER", ""))
    parser.add_argument(
        "--db-only", action="store_true", help="Insert via PostgreSQL only"
    )
    parser.add_argument(
        "--batch-standard-corridors",
        action="store_true",
        help="Seed all standard nostro corridor vault KoreIds",
    )
    parser.add_argument(
        "--from-evidence",
        action="store_true",
        help="Also include koreIds from sovereign evidence fail gates",
    )
    parser.add_argument(
        "--extra-kore-id",
        action="append",
        default=[],
        help="Additional KoreId (repeatable)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify rows exist in ShadowLedgerEntries",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Plan seeds without writing"
    )
    args = parser.parse_args()

    api_base = args.api_base.rstrip("/")

    batch = (
        args.batch_standard_corridors
        or args.from_evidence
        or len(args.extra_kore_id) > 0
    )

    if batch:
        kore_ids = resolve_batch_kore_ids(
            standard=args.batch_standard_corridors,
            from_evidence=args.from_evidence,
            extra=args.extra_kore_id,
        )
        if args.kore_id.strip():
            kore_ids = sorted(set(kore_ids) | {args.kore_id.strip()})
        out = run_batch(
            kore_ids,
            db_only=args.db_only,
            bearer=args.bearer,
            dry_run=args.dry_run,
            verify_only=args.verify_only,
            api_base=api_base,
        )
        print(json.dumps(out, indent=2, default=str))
        return 0 if out.get("ok") else 1

    if args.verify_only:
        kid = args.kore_id.strip()
        if not kid:
            print(
                json.dumps(
                    {"ok": False, "error": "--kore-id required for --verify-only"},
                    indent=2,
                )
            )
            return 1
        out = verify_shadow_in_db([kid])
        print(json.dumps(out, indent=2, default=str))
        return 0 if out.get("ok") else 1

    if not args.kore_id.strip():
        parser.error("Provide --kore-id or use --batch-standard-corridors")

    vault_id = args.vault_id or args.kore_id
    result = seed_one(
        args.kore_id.strip(),
        vault_id=vault_id,
        uetr=args.uetr,
        payment_id=args.payment_id,
        entry_id=args.entry_id,
        amount=args.amount,
        currency=args.currency,
        bearer=args.bearer,
        db_only=args.db_only,
        dry_run=args.dry_run,
        api_base=api_base,
    )
    if not result.get("ok") and not args.bearer and not args.db_only:
        result["hint"] = "Set KORENET_BEARER or use --db-only with KORENET_SQL_PASSWORD"

    if DB_PASS and not args.dry_run and result.get("ok"):
        result["verification"] = verify_shadow_in_db([args.kore_id.strip()])

    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())

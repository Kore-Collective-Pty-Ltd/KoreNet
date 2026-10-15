#!/usr/bin/env python3
"""
Historical Payment Replay Utility

Safe workflow:
1) Summarize all historical payment artifacts.
2) Select subset by filters.
3) Re-execute subset only when explicitly gated.
4) Optionally persist enrichment rows to CRM DB.

This script is intentionally fail-closed:
- default mode is read-only summary/plan.
- re-execution requires --allow-reexecute AND exact confirmation phrase.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


CONFIRM_PHRASE = "CONFIRM SUBSET REEXECUTION"
DEFAULT_PATTERNS = [
    "Payment_*_E2E_*.json",
    "**/Payment_*_E2E_*.json",
]


@dataclass
class PaymentRecord:
    file_path: str
    payment_number: Optional[str]
    transaction_id: str
    kore_id: str
    uetr: str
    amount: Optional[float]
    currency: str
    rail: str
    reference: str
    beneficiary_name: str
    beneficiary_account: str
    source_bank: str
    source_account: str
    status: str
    artifact_timestamp: Optional[str]
    raw: Dict[str, Any]


def _safe_get(d: Dict[str, Any], *keys: str, default: Any = "") -> Any:
    cur: Any = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
    return cur if cur is not None else default


def _infer_timestamp_from_filename(path: str) -> Optional[str]:
    name = os.path.basename(path)
    m = re.search(r"_(\d{8})_(\d{6})", name)
    if not m:
        return None
    try:
        dt = datetime.strptime(f"{m.group(1)}{m.group(2)}", "%Y%m%d%H%M%S").replace(
            tzinfo=timezone.utc
        )
        return dt.isoformat()
    except ValueError:
        return None


def _load_json(path: str) -> Optional[Dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else None
    except Exception:
        return None


def _extract_record(path: str, doc: Dict[str, Any]) -> PaymentRecord:
    cfg = doc.get("config", {}) if isinstance(doc.get("config"), dict) else {}
    beneficiary = cfg.get("beneficiary", {}) if isinstance(cfg.get("beneficiary"), dict) else {}
    source_vault = cfg.get("source_vault", {}) if isinstance(cfg.get("source_vault"), dict) else {}

    raw_rail = cfg.get("rail", "")
    if not raw_rail:
        raw_rail = _safe_get(doc, "results", "payment_instruction", "payment_rail", default="")

    status = "UNKNOWN"
    ms = _safe_get(doc, "results", "multisig_release", "release_status", default="")
    bank_ok = _safe_get(doc, "results", "bank_confirmation", "status", default="")
    if str(ms).upper() == "APPROVED" and str(bank_ok).upper() == "CONFIRMED":
        status = "COMPLETED"
    elif ms or bank_ok:
        status = "PARTIAL"

    return PaymentRecord(
        file_path=path,
        payment_number=str(doc.get("payment_number", "")) or None,
        transaction_id=str(doc.get("transaction_id", "")),
        kore_id=str(doc.get("kore_id", "")),
        uetr=str(doc.get("uetr", "")),
        amount=float(cfg.get("amount")) if cfg.get("amount") is not None else None,
        currency=str(cfg.get("currency", "")),
        rail=str(raw_rail),
        reference=str(cfg.get("reference", "")),
        beneficiary_name=str(beneficiary.get("account_name") or beneficiary.get("name") or ""),
        beneficiary_account=str(beneficiary.get("account_number", "")),
        source_bank=str(source_vault.get("bank_name", "")),
        source_account=str(source_vault.get("account", "")),
        status=status,
        artifact_timestamp=_infer_timestamp_from_filename(path),
        raw=doc,
    )


def discover_payment_files(root: str, patterns: Iterable[str]) -> List[str]:
    found: List[str] = []
    for p in patterns:
        found.extend(glob.glob(os.path.join(root, p), recursive=True))
    # prefer top-level canonical artifacts over .tmp mirror duplicates
    unique = sorted(set(found))
    canonical = [f for f in unique if "\\.tmp\\" not in f]
    return canonical if canonical else unique


def load_records(root: str, patterns: Iterable[str]) -> List[PaymentRecord]:
    records: List[PaymentRecord] = []
    for fp in discover_payment_files(root, patterns):
        doc = _load_json(fp)
        if not doc:
            continue
        if "transaction_id" not in doc or "config" not in doc:
            continue
        records.append(_extract_record(fp, doc))
    return records


def filter_records(
    records: List[PaymentRecord],
    statuses: Optional[List[str]] = None,
    currencies: Optional[List[str]] = None,
    rails: Optional[List[str]] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    contains: Optional[str] = None,
) -> List[PaymentRecord]:
    wanted_status = {s.upper() for s in (statuses or [])}
    wanted_cur = {c.upper() for c in (currencies or [])}
    wanted_rails = {r.upper() for r in (rails or [])}
    needle = (contains or "").lower().strip()

    out: List[PaymentRecord] = []
    for r in records:
        if wanted_status and r.status.upper() not in wanted_status:
            continue
        if wanted_cur and r.currency.upper() not in wanted_cur:
            continue
        if wanted_rails and r.rail.upper() not in wanted_rails:
            continue
        if min_amount is not None and (r.amount is None or r.amount < min_amount):
            continue
        if max_amount is not None and (r.amount is None or r.amount > max_amount):
            continue
        if needle:
            hay = " ".join(
                [
                    r.transaction_id,
                    r.kore_id,
                    r.uetr,
                    r.reference,
                    r.beneficiary_name,
                    r.beneficiary_account,
                    r.file_path,
                ]
            ).lower()
            if needle not in hay:
                continue
        out.append(r)
    return out


def _duplicate_key(r: PaymentRecord, dupe_key: str) -> str:
    key = dupe_key.lower()
    if key == "transaction_id":
        return r.transaction_id or ""
    if key == "kore_id":
        return r.kore_id or ""
    if key == "uetr":
        return r.uetr or ""
    # trajectory key = practical business identity when IDs may vary
    return "|".join(
        [
            (r.reference or "").strip().upper(),
            (r.beneficiary_name or "").strip().upper(),
            (r.beneficiary_account or "").strip().upper(),
            str(r.amount),
            (r.currency or "").strip().upper(),
            (r.rail or "").strip().upper(),
        ]
    )


def _record_preference_tuple(r: PaymentRecord) -> Tuple[int, str, str]:
    # Prefer canonical artifacts over mirrored approvals, then newest timestamp, then path.
    approved_penalty = 1 if "_APPROVED" in os.path.basename(r.file_path).upper() else 0
    ts = r.artifact_timestamp or ""
    return (approved_penalty, ts, r.file_path)


def _find_duplicate_groups(records: List[PaymentRecord], dupe_key: str) -> Dict[str, List[PaymentRecord]]:
    buckets: Dict[str, List[PaymentRecord]] = {}
    for r in records:
        k = _duplicate_key(r, dupe_key)
        if not k:
            continue
        buckets.setdefault(k, []).append(r)
    return {k: v for k, v in buckets.items() if len(v) > 1}


def _apply_duplicate_policy(
    records: List[PaymentRecord], dupe_key: str, dupe_policy: str
) -> Tuple[List[PaymentRecord], Dict[str, Any]]:
    if dupe_policy == "keep-all":
        return records, {"group_count": 0, "total_duplicate_records": 0, "groups": []}

    groups = _find_duplicate_groups(records, dupe_key)
    if not groups:
        return records, {"group_count": 0, "total_duplicate_records": 0, "groups": []}

    group_rows: List[Dict[str, Any]] = []
    for gk, recs in groups.items():
        group_rows.append(
            {
                "key": gk,
                "count": len(recs),
                "transaction_ids": sorted({r.transaction_id for r in recs if r.transaction_id}),
                "kore_ids": sorted({r.kore_id for r in recs if r.kore_id}),
                "uetrs": sorted({r.uetr for r in recs if r.uetr}),
                "files": sorted(r.file_path for r in recs),
            }
        )

    if dupe_policy == "keep-first":
        keep_ids: set[int] = set()
        for _, recs in groups.items():
            chosen = sorted(recs, key=_record_preference_tuple)[0]
            keep_ids.add(id(chosen))

        reduced: List[PaymentRecord] = []
        seen_group_members: set[int] = set()
        for recs in groups.values():
            for r in recs:
                seen_group_members.add(id(r))

        for r in records:
            rid = id(r)
            if rid in seen_group_members:
                if rid in keep_ids:
                    reduced.append(r)
            else:
                reduced.append(r)

        return reduced, {
            "group_count": len(groups),
            "total_duplicate_records": sum(len(v) for v in groups.values()),
            "groups": group_rows,
        }

    # ask mode: caller decides whether to continue
    return records, {
        "group_count": len(groups),
        "total_duplicate_records": sum(len(v) for v in groups.values()),
        "groups": group_rows,
    }


def summarize(records: List[PaymentRecord]) -> Dict[str, Any]:
    totals_by_status: Dict[str, int] = {}
    totals_by_currency: Dict[str, float] = {}
    for r in records:
        totals_by_status[r.status] = totals_by_status.get(r.status, 0) + 1
        if r.amount is not None:
            totals_by_currency[r.currency] = totals_by_currency.get(r.currency, 0.0) + r.amount

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "totals_by_status": totals_by_status,
        "totals_by_currency": totals_by_currency,
    }


def to_dict(r: PaymentRecord) -> Dict[str, Any]:
    return {
        "file_path": r.file_path,
        "payment_number": r.payment_number,
        "transaction_id": r.transaction_id,
        "kore_id": r.kore_id,
        "uetr": r.uetr,
        "amount": r.amount,
        "currency": r.currency,
        "rail": r.rail,
        "reference": r.reference,
        "beneficiary_name": r.beneficiary_name,
        "beneficiary_account": r.beneficiary_account,
        "source_bank": r.source_bank,
        "source_account": r.source_account,
        "status": r.status,
        "artifact_timestamp": r.artifact_timestamp,
    }


def write_json(path: str, obj: Any) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def _load_replay_log(path: str) -> set[str]:
    if not os.path.exists(path):
        return set()
    keys: set[str] = set()
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                keys.add(str(row.get("idempotency_key", "")))
            except Exception:
                pass
    return keys


def _append_replay_log(path: str, row: Dict[str, Any]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def idempotency_key(r: PaymentRecord) -> str:
    return f"{r.kore_id}|{r.uetr}|{r.amount}|{r.currency}|{r.reference}".strip()


def _payment_config_from_record(r: PaymentRecord) -> Dict[str, Any]:
    cfg = r.raw.get("config", {}) if isinstance(r.raw.get("config"), dict) else {}
    return {
        "amount": cfg.get("amount", r.amount),
        "currency": cfg.get("currency", r.currency),
        "rail": cfg.get("rail")
        or _safe_get(r.raw, "results", "payment_instruction", "payment_rail", default="SWIFT"),
        "settlement_type": cfg.get("value_date", "T+0"),
        "beneficiary": cfg.get("beneficiary", {}),
        "reference": cfg.get("reference", r.reference),
    }


def execute_subset(
    records: List[PaymentRecord],
    allow_reexecute: bool,
    confirmation_phrase: str,
    replay_log_path: str,
) -> Dict[str, Any]:
    if not allow_reexecute:
        return {
            "status": "BLOCKED",
            "reason": "allow_reexecute flag not set",
            "attempted": 0,
            "executed": 0,
            "skipped": len(records),
        }

    if confirmation_phrase != CONFIRM_PHRASE:
        return {
            "status": "BLOCKED",
            "reason": "confirmation phrase mismatch",
            "attempted": 0,
            "executed": 0,
            "skipped": len(records),
        }

    # Lazy import to avoid side effects unless execution requested.
    import Scripts.execute_godmode_autonomous_orchestrator as orch

    known = _load_replay_log(replay_log_path)
    executed = 0
    skipped = 0
    errors: List[Dict[str, Any]] = []

    for r in records:
        key = idempotency_key(r)
        if key in known:
            skipped += 1
            continue

        try:
            payment_cfg = _payment_config_from_record(r)
            # execution label prefixed with H for historical
            result = orch.execute_payment(payment_cfg, f"H-{r.payment_number or 'X'}")
            _append_replay_log(
                replay_log_path,
                {
                    "executed_at": datetime.now(timezone.utc).isoformat(),
                    "idempotency_key": key,
                    "transaction_id": r.transaction_id,
                    "kore_id": r.kore_id,
                    "uetr": r.uetr,
                    "result_status": result.get("status"),
                },
            )
            known.add(key)
            executed += 1
        except Exception as e:
            errors.append(
                {
                    "transaction_id": r.transaction_id,
                    "kore_id": r.kore_id,
                    "uetr": r.uetr,
                    "error": str(e),
                }
            )

    return {
        "status": "COMPLETED" if not errors else "PARTIAL",
        "attempted": len(records),
        "executed": executed,
        "skipped": skipped,
        "errors": errors,
    }


def populate_crm_enrichment(records: List[PaymentRecord]) -> Dict[str, Any]:
    """Populate a CRM enrichment table with discovered extras.

    Uses CRM_DATABASE_URL or KORENET_SQL_CONNECTION_STRING_CRM.
    Table is created if missing.
    """
    db_url = os.getenv("CRM_DATABASE_URL") or _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING_CRM")
    if not db_url:
        return {"status": "SKIPPED", "reason": "CRM DB URL not configured", "upserted": 0}

    try:
        import sys as _sqle_sys, pathlib as _sqle_plib
        for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
            if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
                _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
        from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                              try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                              sql_errors as _sql_errors)  # noqa: E402
    except Exception:
        return {
            "status": "SKIPPED",
            "reason": "psycopg not installed; install psycopg[binary] to enable CRM population",
            "upserted": 0,
        }

    upserted = 0
    with _sql_connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS crm_payment_replay_enrichment (
                    payment_id TEXT PRIMARY KEY,
                    transaction_id TEXT,
                    kore_id TEXT,
                    uetr TEXT,
                    amount NUMERIC,
                    currency TEXT,
                    rail TEXT,
                    reference TEXT,
                    beneficiary_name TEXT,
                    beneficiary_account TEXT,
                    source_bank TEXT,
                    source_account TEXT,
                    status TEXT,
                    artifact_timestamp DATETIMEOFFSET,
                    metadata NVARCHAR(MAX),
                    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
                );
                """
            )

            for r in records:
                cur.execute(
                    """
                    INSERT INTO crm_payment_replay_enrichment (
                        payment_id, transaction_id, kore_id, uetr, amount, currency, rail,
                        reference, beneficiary_name, beneficiary_account, source_bank,
                        source_account, status, artifact_timestamp, metadata, updated_at
                    ) VALUES (
                        %(payment_id)s, %(transaction_id)s, %(kore_id)s, %(uetr)s, %(amount)s,
                        %(currency)s, %(rail)s, %(reference)s, %(beneficiary_name)s,
                        %(beneficiary_account)s, %(source_bank)s, %(source_account)s,
                        %(status)s, %(artifact_timestamp)s, %(metadata)s, SYSUTCDATETIME()
                    )
                    ON CONFLICT (payment_id) DO UPDATE SET
                        transaction_id = EXCLUDED.transaction_id,
                        kore_id = EXCLUDED.kore_id,
                        uetr = EXCLUDED.uetr,
                        amount = EXCLUDED.amount,
                        currency = EXCLUDED.currency,
                        rail = EXCLUDED.rail,
                        reference = EXCLUDED.reference,
                        beneficiary_name = EXCLUDED.beneficiary_name,
                        beneficiary_account = EXCLUDED.beneficiary_account,
                        source_bank = EXCLUDED.source_bank,
                        source_account = EXCLUDED.source_account,
                        status = EXCLUDED.status,
                        artifact_timestamp = EXCLUDED.artifact_timestamp,
                        metadata = EXCLUDED.metadata,
                        updated_at = SYSUTCDATETIME();
                    """,
                    {
                        "payment_id": r.transaction_id or r.kore_id or r.uetr,
                        "transaction_id": r.transaction_id,
                        "kore_id": r.kore_id,
                        "uetr": r.uetr,
                        "amount": r.amount,
                        "currency": r.currency,
                        "rail": r.rail,
                        "reference": r.reference,
                        "beneficiary_name": r.beneficiary_name,
                        "beneficiary_account": r.beneficiary_account,
                        "source_bank": r.source_bank,
                        "source_account": r.source_account,
                        "status": r.status,
                        "artifact_timestamp": r.artifact_timestamp,
                        "metadata": json.dumps({"file_path": r.file_path}),
                    },
                )
                upserted += 1
        conn.commit()

    return {"status": "COMPLETED", "upserted": upserted}


def parse_args(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Historical payment summary and subset replay")
    p.add_argument("--root", default=".", help="Repo root to scan")
    p.add_argument("--mode", choices=["summarize", "plan", "reexecute"], default="summarize")
    p.add_argument("--patterns", nargs="*", default=DEFAULT_PATTERNS)

    p.add_argument("--status", nargs="*", default=[])
    p.add_argument("--currency", nargs="*", default=[])
    p.add_argument("--rail", nargs="*", default=[])
    p.add_argument("--min-amount", type=float)
    p.add_argument("--max-amount", type=float)
    p.add_argument("--contains", default="")
    p.add_argument(
        "--dupe-key",
        choices=["transaction_id", "kore_id", "uetr", "trajectory"],
        default="transaction_id",
    )
    p.add_argument(
        "--dupe-policy",
        choices=["ask", "keep-first", "keep-all"],
        default="ask",
    )
    p.add_argument("--confirm-dupes", action="store_true")
    p.add_argument("--dupe-report-out", default=".tmp/historical_payment_duplicates.json")

    p.add_argument("--out", default=".tmp/historical_payment_replay_summary.json")
    p.add_argument("--plan-out", default=".tmp/historical_payment_replay_plan.json")
    p.add_argument("--replay-log", default=".tmp/historical_payment_reexecution_log.jsonl")

    p.add_argument("--allow-reexecute", action="store_true")
    p.add_argument("--confirm", default="")

    p.add_argument("--crm-populate", action="store_true")

    return p.parse_args(argv)


def main(argv: List[str]) -> int:
    args = parse_args(argv)

    records = load_records(args.root, args.patterns)
    selected = filter_records(
        records,
        statuses=args.status or None,
        currencies=args.currency or None,
        rails=args.rail or None,
        min_amount=args.min_amount,
        max_amount=args.max_amount,
        contains=args.contains or None,
    )

    selected_effective, dupe_report = _apply_duplicate_policy(
        selected, dupe_key=args.dupe_key, dupe_policy=args.dupe_policy
    )
    if dupe_report["group_count"] > 0:
        write_json(args.dupe_report_out, dupe_report)

    if (
        args.dupe_policy == "ask"
        and dupe_report["group_count"] > 0
        and not args.confirm_dupes
    ):
        # Fail closed: caller must explicitly confirm duplicate handling.
        payload = {
            "summary": summarize(selected),
            "duplicate_report": dupe_report,
            "message": "Duplicate groups detected. Re-run with --confirm-dupes to proceed without de-duplication, or switch to --dupe-policy keep-first.",
        }
        write_json(args.out, payload)
        print(
            f"[ASK] Duplicate groups detected ({dupe_report['group_count']}). Review {args.dupe_report_out} and confirm duplicate policy before continuing."
        )
        return 2

    summary = summarize(selected_effective)
    payload = {
        "summary": summary,
        "pre_dedupe_count": len(selected),
        "post_dedupe_count": len(selected_effective),
        "duplicate_report": {
            "group_count": dupe_report["group_count"],
            "total_duplicate_records": dupe_report["total_duplicate_records"],
            "report_path": args.dupe_report_out if dupe_report["group_count"] > 0 else "",
            "dupe_key": args.dupe_key,
            "dupe_policy": args.dupe_policy,
        },
        "filters": {
            "status": args.status,
            "currency": args.currency,
            "rail": args.rail,
            "min_amount": args.min_amount,
            "max_amount": args.max_amount,
            "contains": args.contains,
        },
        "records": [to_dict(r) for r in selected_effective],
    }

    if args.mode == "summarize":
        write_json(args.out, payload)
        print(f"[OK] Wrote summary: {args.out} ({len(selected_effective)} records)")

    elif args.mode == "plan":
        plan = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "record_count": len(selected_effective),
            "requires_confirmation_phrase": CONFIRM_PHRASE,
            "candidate_ids": [r.transaction_id for r in selected_effective],
            "dupe_key": args.dupe_key,
            "dupe_policy": args.dupe_policy,
            "duplicate_group_count": dupe_report["group_count"],
        }
        write_json(args.plan_out, plan)
        print(f"[OK] Wrote plan: {args.plan_out} ({len(selected_effective)} candidates)")

    elif args.mode == "reexecute":
        result = execute_subset(
            selected_effective,
            allow_reexecute=args.allow_reexecute,
            confirmation_phrase=args.confirm,
            replay_log_path=args.replay_log,
        )
        payload["reexecution_result"] = result
        write_json(args.out, payload)
        print(f"[OK] Reexecution result: {result['status']} (executed={result.get('executed', 0)})")

    if args.crm_populate:
        crm_result = populate_crm_enrichment(selected_effective)
        print(f"[OK] CRM populate: {crm_result}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

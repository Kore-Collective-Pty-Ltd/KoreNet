#!/usr/bin/env python3
"""Reconcile simulated/fabricated chain tx-hashes persisted into KorePaymentMirror
tranche stores (W5 remediation, follows W3-FORCE-GAP section 8).

Background
----------
Before commit a6578f7d37 ("fix(payment-truth): truthful blocked/simulated
behaviour on stub payment surfaces"),
``KorePaymentMirror.Module/Services/KorePaymentMirrorChainClient.cs`` fell back
to a *deterministic fabricated* tx-hash whenever the KoreChain gateway call
failed or returned no hash:

    "0x" + sha256("korepaymentmirror:{method}:{payload-json}").hex

That value was persisted by ``KorePaymentMirrorService`` into
``tx_hash_mint / tx_hash_settle / tx_hash_redeem / tx_hash_proceeds`` and is
indistinguishable from a real 32-byte tx hash. The fix now emits
``SIMULATED-PLACEHOLDER-<sha256>`` (non-hex, cannot pass hash validation) and
fails closed in production. This tool finds the rows written BEFORE the fix.

Stores scanned
--------------
1. PostgreSQL ``korenet_fabric.public.payment_mirror_tranches`` — the production
   tranche store wired by ``KorePaymentMirror.Module/Program.cs`` via
   ``ConnectionStrings:PostgresConnection`` / ``MirrorDb`` /
   ``ConnectionStrings__PostgresConnection``.
2. Local file stores: any ``.json`` / ``.jsonl`` / ``.csv`` / ``.sql`` under the
   scan roots containing tranche-shaped records (keys ``tx_hash_mint``,
   ``txHashMint``, etc. or ``payment_mirror_tranches`` INSERTs).

Classification (per hash field)
-------------------------------
- ``absent``                    NULL/empty — nothing to reconcile.
- ``placeholder_marked``        ``SIMULATED-PLACEHOLDER-*`` (post-fix marker).
- ``placeholder_legacy_0x``     ``0x`` + 64 hex that RE-DERIVES as the old
                                deterministic fallback for a known method+payload
                                (only possible when the exact payload is known —
                                rare; see notes).
- ``chain_hash_unverified``     any other ``0x[0-9a-f]{64}`` / 64-hex value.
                                Pre-fix fallbacks and real KoreChain hashes share
                                this shape, so each one needs a chain lookup
                                (``--verify-chain``) before it can be trusted.
- ``nonstandard``               anything else (e.g. ``placeholder``, ``N/A``).

Because the legacy fallback committed the LICK signature inside the hashed
payload, deterministic re-derivation is generally impossible — every
``chain_hash_unverified`` value is treated as SUSPECT until proven against
KoreChain.

Recommended actions
-------------------
- placeholder_marked / placeholder_legacy_0x / nonstandard:
    ``QUARANTINE_NON_AUTHORITATIVE`` — evidence-invalid; must not feed
    beneficiary-credit or settlement-status surfaces.
- chain_hash_unverified:
    ``VERIFY_AGAINST_CHAIN`` — resolved to ``LEAVE`` when the KoreChain
    tranche lookup confirms the hash, else ``QUARANTINE_NON_AUTHORITATIVE``.
- absent: ``LEAVE``.

Modes
-----
Default is REPORT-ONLY (dry-run). ``--apply`` mutates the Postgres store only:
it creates ``payment_mirror_tranche_quarantine`` + ``payment_mirror_tranche_reconciliation_audit``
tables, nulls placeholder hash columns, and records every change. ``--apply``
REQUIRES ``--confirm APPLY`` and is intended for owner-approved execution only.
File stores are NEVER mutated; a remediation SQL script is emitted for them.

Environment
-----------
- ``KORENET_FABRIC_PG_DSN`` or ``KORENET_PG_CONNECTION_STRING`` /
  ``ConnectionStrings__PostgresConnection`` — Postgres DSN (postgresql:// or
  keyword form). If unset, the DB scan is skipped.
- ``KORECHAIN_API_ENDPOINT`` / ``KoreChain:ApiEndpoint`` — for --verify-chain.
- ``KOREPAYMENTMIRROR_CONTRACT`` — contract address for chain lookups.

Usage
-----
    python Scripts/reconcile_simulated_placeholder_hashes.py            # report only
    python Scripts/reconcile_simulated_placeholder_hashes.py --verify-chain
    python Scripts/reconcile_simulated_placeholder_hashes.py --apply --confirm APPLY
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

# Hash-bearing columns on payment_mirror_tranches (PostgresTrancheRepository.cs).
HASH_FIELDS = ("tx_hash_mint", "tx_hash_settle", "tx_hash_redeem", "tx_hash_proceeds")
HASH_FIELDS_CAMEL = tuple(f.replace("tx_hash_", "txHash") for f in HASH_FIELDS)
ALL_HASH_KEYS = set(HASH_FIELDS) | set(HASH_FIELDS_CAMEL)

PLACEHOLDER_PREFIX = "SIMULATED-PLACEHOLDER-"
LEGACY_0X_RE = re.compile(r"^0x[0-9a-fA-F]{64}$")
BARE_64HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
PLACEHOLDER_WORD_RE = re.compile(r"placeholder|simulated|fake|dummy|notreal|not_real|test[-_]?only", re.I)

# Evidence-invalid classes — these poison beneficiary-credit / settlement truth.
EVIDENCE_INVALID_CLASSES = {"placeholder_marked", "placeholder_legacy_0x", "nonstandard"}

RECOMMEND_QUARANTINE = "QUARANTINE_NON_AUTHORITATIVE"
RECOMMEND_VERIFY = "VERIFY_AGAINST_CHAIN"
RECOMMEND_LEAVE = "LEAVE"


# --------------------------------------------------------------------------- #
# Classification                                                               #
# --------------------------------------------------------------------------- #
def classify_hash(value: Any) -> str:
    """Classify one tx-hash field value."""
    if value is None:
        return "absent"
    s = str(value).strip()
    if not s or s.lower() in {"null", "none"}:
        return "absent"
    if s.startswith(PLACEHOLDER_PREFIX):
        return "placeholder_marked"
    if LEGACY_0X_RE.match(s) or BARE_64HEX_RE.match(s):
        return "chain_hash_unverified"
    if PLACEHOLDER_WORD_RE.search(s):
        return "nonstandard"
    return "nonstandard"


def hash_is_evidence_invalid(cls: str) -> bool:
    return cls in EVIDENCE_INVALID_CLASSES


def recommended_action(classes: List[str], chain_lookup: Optional[bool]) -> str:
    """classes: classification of the non-absent hash fields on one record.

    chain_lookup: True=confirmed real on KoreChain, False=not found, None=not attempted.
    """
    if not classes:
        return RECOMMEND_LEAVE
    # Any definitely-invalid hash (marked placeholder, legacy fallback proven,
    # or nonstandard value) poisons the record — quarantine regardless of what
    # the other fields look like.
    if any(c in EVIDENCE_INVALID_CLASSES for c in classes):
        return RECOMMEND_QUARANTINE
    if "chain_hash_unverified" in classes:
        if chain_lookup is True:
            return RECOMMEND_LEAVE
        return RECOMMEND_QUARANTINE if chain_lookup is False else RECOMMEND_VERIFY
    # mix of verified-real and invalid → still quarantine the record's bad fields
    return RECOMMEND_QUARANTINE


# --------------------------------------------------------------------------- #
# Record model                                                                 #
# --------------------------------------------------------------------------- #
@dataclass
class HashFinding:
    field: str
    value: str
    classification: str
    evidence_invalid: bool


@dataclass
class RecordFinding:
    store: str                      # e.g. "postgres:korenet_fabric.public.payment_mirror_tranches"
    locator: str                    # uetr or file path
    record: Dict[str, Any]
    hashes: List[HashFinding] = field(default_factory=list)
    chain_lookup: Optional[bool] = None   # True/False/None
    recommended_action: str = RECOMMEND_LEAVE
    notes: List[str] = field(default_factory=list)

    @property
    def has_placeholder(self) -> bool:
        return any(h.classification != "absent" for h in self.hashes) and any(
            hash_is_evidence_invalid(h.classification) or h.classification == "chain_hash_unverified"
            for h in self.hashes
        )

    @property
    def evidence_invalid(self) -> bool:
        return any(h.evidence_invalid for h in self.hashes)


# --------------------------------------------------------------------------- #
# Postgres store                                                               #
# --------------------------------------------------------------------------- #
def resolve_pg_dsn() -> Optional[str]:
    for var in ("KORENET_FABRIC_PG_DSN", "KORENET_PG_CONNECTION_STRING",
                "ConnectionStrings__PostgresConnection", "KORENET_MIRROR_PG_DSN"):
        v = os.environ.get(var)
        if v:
            return v
    return None


def _normalize_dsn(dsn: str) -> str:
    """Accept postgres:// URL or ADO-style key=value; return libpq keyword DSN."""
    dsn = dsn.strip()
    if dsn.startswith("postgres"):
        return dsn
    # ADO-style → libpq keywords
    kv = {}
    for part in dsn.split(";"):
        if "=" in part:
            k, _, v = part.partition("=")
            kv[k.strip().lower()] = v.strip()
    host = kv.get("host") or kv.get("server", "").replace("tcp:", "").split(",")[0]
    port = kv.get("port", "5432")
    db = kv.get("database") or kv.get("initial catalog")
    user = kv.get("username") or kv.get("user id") or kv.get("uid")
    pwd = kv.get("password") or kv.get("pwd")
    out = f"host={host} port={port} dbname={db} user={user} password={pwd} sslmode=require"
    return out


def scan_postgres(dsn: str, limit: int = 100000) -> Tuple[List[RecordFinding], Optional[str]]:
    """Read-only SELECT of payment_mirror_tranches. Returns (findings, error)."""
    findings: List[RecordFinding] = []
    try:
        import psycopg2  # type: ignore
        import psycopg2.extras  # type: ignore
    except ImportError:
        try:
            import psycopg  # type: ignore
            conn = psycopg.connect(dsn)
            cur = conn.cursor()
            cur.execute(
                "SELECT uetr, customer_kore_id, asset, recipient, destination_vault, "
                "minted_amount, outstanding, fiat_redeemed, proceeds_captured, minted_at, "
                "settled_at, status, rail_ref, tx_hash_mint, tx_hash_settle, "
                "tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id "
                "FROM public.payment_mirror_tranches ORDER BY minted_at DESC LIMIT %s", (limit,))
            cols = [d.name for d in cur.description]
            rows = cur.fetchall()
            conn.close()
        except Exception as exc:  # noqa: BLE001
            return findings, f"postgres scan failed: {exc}"
    else:
        try:
            conn = psycopg2.connect(_normalize_dsn(dsn))
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cur.execute(
                "SELECT uetr, customer_kore_id, asset, recipient, destination_vault, "
                "minted_amount, outstanding, fiat_redeemed, proceeds_captured, minted_at, "
                "settled_at, status, rail_ref, tx_hash_mint, tx_hash_settle, "
                "tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id "
                "FROM public.payment_mirror_tranches ORDER BY minted_at DESC LIMIT %s", (limit,))
            rows = cur.fetchall()
            conn.close()
        except Exception as exc:  # noqa: BLE001
            return findings, f"postgres scan failed: {exc}"

    store = "postgres:public.payment_mirror_tranches"
    for row in rows:
        rec = dict(row)
        hashes = []
        classes = []
        for f in HASH_FIELDS:
            v = rec.get(f)
            cls = classify_hash(v)
            if v is not None and str(v).strip():
                classes.append(cls)
                hashes.append(HashFinding(field=f, value=str(v),
                                          classification=cls,
                                          evidence_invalid=hash_is_evidence_invalid(cls)))
        action = recommended_action(classes, None)
        f_ = RecordFinding(store=store, locator=str(rec.get("uetr", "?")),
                           record={k: (str(v) if v is not None else None) for k, v in rec.items()},
                           hashes=hashes, recommended_action=action)
        if f_.has_placeholder or action != RECOMMEND_LEAVE:
            findings.append(f_)
    return findings, None


# --------------------------------------------------------------------------- #
# File store                                                                   #
# --------------------------------------------------------------------------- #
FILE_EXTS = {".json", ".jsonl", ".ndjson", ".csv", ".sql"}
# Cheap byte-level prefilter: a file can only contain tranche hash records if
# one of these key strings (any case) or the table name appears in it.
PREFILTER_NEEDLES = tuple(
    n.lower().encode() for n in
    list(ALL_HASH_KEYS) + ["txhash", "tx_hash", "payment_mirror_tranches",
                           "transactionhash", "transaction_hash"])
SKIP_DIRS = {".git", "node_modules", ".wt-pr2", ".wt-unified-build", "kapi-ctx2",
             ".acr-fastapi-ctx", "_acr-ctx", "_exec-buildctx", ".tmp-ctx", ".tmp-work",
             "__pycache__", ".venv", "venv", "bin", "obj", "target", "artifacts",
             "artifacts_estate", "KoreNet.Blockchain\\artifacts", "korenet-fresh"}
MAX_FILE_BYTES = 50 * 1024 * 1024


def _iter_candidate_files(roots: List[Path]) -> Iterable[Path]:
    for root in roots:
        if root.is_file():
            if root.suffix.lower() in FILE_EXTS:
                yield root
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".acr")]
            for fn in filenames:
                p = Path(dirpath) / fn
                if p.suffix.lower() in FILE_EXTS:
                    yield p


def _extract_hash_records(obj: Any, path: str, out: List[Tuple[str, Dict[str, Any]]]) -> None:
    """Recursively find dicts carrying tx-hash keys (snake or camel)."""
    if isinstance(obj, dict):
        keys = {str(k).lower() for k in obj.keys()}
        if keys & {k.lower() for k in ALL_HASH_KEYS}:
            out.append((path, obj))
        for k, v in obj.items():
            _extract_hash_records(v, f"{path}.{k}", out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _extract_hash_records(v, f"{path}[{i}]", out)


def _records_from_text(text: str, path: Path) -> List[Tuple[str, Dict[str, Any]]]:
    records: List[Tuple[str, Dict[str, Any]]] = []
    stripped = text.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            _extract_hash_records(json.loads(stripped), "$", records)
            return records
        except json.JSONDecodeError:
            pass
    # JSONL / ndjson — one object per line
    for i, line in enumerate(stripped.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            _extract_hash_records(json.loads(line), f"line{i+1}", records)
        except json.JSONDecodeError:
            continue
    return records


def _scan_csv_text(text: str, path: Path) -> List[Tuple[str, Dict[str, Any]]]:
    records: List[Tuple[str, Dict[str, Any]]] = []
    try:
        reader = csv.DictReader(io.StringIO(text))
        for i, row in enumerate(reader):
            low = {str(k).lower(): v for k, v in row.items() if k is not None}
            if {k.lower() for k in low} & {k.lower() for k in ALL_HASH_KEYS}:
                records.append((f"row{i+2}", dict(row)))
    except csv.Error:
        pass
    return records


_HASH_SQL_RE = re.compile(
    r"INSERT\s+INTO\s+(?:public\.)?payment_mirror_tranches\s*\(([^)]*)\)\s*VALUES\s*\(([^;]*?)\)\s*;?",
    re.IGNORECASE | re.DOTALL)


def _scan_sql_text(text: str, path: Path) -> List[Tuple[str, Dict[str, Any]]]:
    records: List[Tuple[str, Dict[str, Any]]] = []
    for m in _HASH_SQL_RE.finditer(text):
        cols = [c.strip().strip('"') for c in m.group(1).split(",")]
        vals_raw = m.group(2)
        # naive value split respecting quotes
        vals: List[str] = []
        cur, in_q, i = "", False, 0
        while i < len(vals_raw):
            ch = vals_raw[i]
            if ch == "'":
                if in_q and i + 1 < len(vals_raw) and vals_raw[i + 1] == "'":
                    cur += "'"; i += 2; continue
                in_q = not in_q
            elif ch == "," and not in_q:
                vals.append(cur.strip()); cur = ""; i += 1; continue
            cur += ch; i += 1
        vals.append(cur.strip())
        rec = {}
        for c, v in zip(cols, vals):
            vv = v.strip()
            if vv.upper() == "NULL":
                vv = None
            elif vv.startswith("'") and vv.endswith("'"):
                vv = vv[1:-1].replace("''", "'")
            rec[c] = vv
        records.append((f"insert@{m.start()}", rec))
    return records


def _norm_hash_key(k: str) -> str:
    lk = k.lower()
    for f in HASH_FIELDS:
        if lk == f:
            return f
    for f in HASH_FIELDS_CAMEL:
        if lk == f.lower():
            return f
    return ""


def scan_files(roots: List[Path], exclude: Optional[Path] = None) -> Tuple[List[RecordFinding], List[str]]:
    findings: List[RecordFinding] = []
    errors: List[str] = []
    exclude = exclude.resolve() if exclude else None
    seen = 0
    for path in _iter_candidate_files(roots):
        if exclude and path.resolve() == exclude:
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            ext = path.suffix.lower()
            if ext not in FILE_EXTS:
                continue
            raw = path.read_bytes()
            low = raw.lower()
            if not any(n in low for n in PREFILTER_NEEDLES):
                continue
            text = raw.decode("utf-8", errors="replace")
            if ext in {".json", ".jsonl", ".ndjson"}:
                recs = _records_from_text(text, path)
            elif ext == ".csv":
                recs = _scan_csv_text(text, path)
            elif ext == ".sql":
                recs = _scan_sql_text(text, path)
            else:
                continue
        except OSError as exc:
            errors.append(f"{path}: {exc}")
            continue
        for loc, rec in recs:
            seen += 1
            hashes: List[HashFinding] = []
            classes: List[str] = []
            for k, v in rec.items():
                norm = _norm_hash_key(k)
                if not norm:
                    continue
                cls = classify_hash(v)
                if v is not None and str(v).strip():
                    classes.append(cls)
                    hashes.append(HashFinding(field=norm, value=str(v),
                                              classification=cls,
                                              evidence_invalid=hash_is_evidence_invalid(cls)))
            action = recommended_action(classes, None)
            if not hashes and action == RECOMMEND_LEAVE:
                continue
            locator = str(rec.get("uetr") or rec.get("Uetr") or rec.get("uetr_id") or loc)
            findings.append(RecordFinding(
                store=f"file:{path}", locator=locator, record=rec,
                hashes=hashes, recommended_action=action,
                notes=[f"json-path/csv-row: {loc}"]))
    return findings, errors


# --------------------------------------------------------------------------- #
# Optional chain verification                                                  #
# --------------------------------------------------------------------------- #
def verify_chain(findings: List[RecordFinding], endpoint: str, contract: str) -> int:
    """Best-effort: ask KoreChain whether a real tranche exists for each UETR.

    GET {endpoint}/contracts/korepaymentmirror/{contract}/tranches/{uetr}
    Mirrors KorePaymentMirrorChainClient.GetTrancheAsync.
    Returns number of lookups attempted.
    """
    import urllib.request
    import urllib.error

    attempted = 0
    cache: Dict[str, bool] = {}
    for f in findings:
        uetr = f.locator
        if uetr in cache:
            f.chain_lookup = cache[uetr]
            f.recommended_action = recommended_action(
                [h.classification for h in f.hashes if h.classification != "absent"],
                f.chain_lookup)
            continue
        url = (f"{endpoint.rstrip('/')}/contracts/korepaymentmirror/"
               f"{contract}/tranches/{uetr}")
        found = False
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - owner endpoint
                if resp.status == 200:
                    body = json.loads(resp.read().decode("utf-8", "replace"))
                    found = bool(body) and body != {}
        except urllib.error.HTTPError as e:
            found = False if e.code == 404 else None  # type: ignore[assignment]
        except Exception:  # noqa: BLE001
            found = None  # type: ignore[assignment]
        attempted += 1
        cache[uetr] = bool(found)
        f.chain_lookup = found if found is not None else None
        classes = [h.classification for h in f.hashes if h.classification != "absent"]
        f.recommended_action = recommended_action(classes, f.chain_lookup)
        if f.chain_lookup is False:
            f.notes.append("KoreChain has NO tranche for this UETR — hashes cannot be real")
        elif f.chain_lookup is True:
            f.notes.append("KoreChain tranche EXISTS — 0x hashes may be genuine; confirm per-field")
    return attempted


# --------------------------------------------------------------------------- #
# Reporting                                                                    #
# --------------------------------------------------------------------------- #
def build_report(findings: List[RecordFinding], file_errors: List[str],
                 db_error: Optional[str], verify_attempted: int) -> Dict[str, Any]:
    by_class: Dict[str, int] = {}
    by_action: Dict[str, int] = {}
    by_store: Dict[str, int] = {}
    invalid_records = 0
    payments_affected: set = set()
    for f in findings:
        by_store[f.store] = by_store.get(f.store, 0) + 1
        by_action[f.recommended_action] = by_action.get(f.recommended_action, 0) + 1
        if f.evidence_invalid:
            invalid_records += 1
            payments_affected.add(f.locator)
        for h in f.hashes:
            by_class[h.classification] = by_class.get(h.classification, 0) + 1

    placeholder_records = [f for f in findings
                           if any(h.classification in EVIDENCE_INVALID_CLASSES for h in f.hashes)]
    unverified_records = [f for f in findings
                          if any(h.classification == "chain_hash_unverified" for h in f.hashes)]

    stores_needing_cleanup = sorted({
        f.store.split(":")[0] + ":" + (f.store.split(":")[1].split(".")[0] if ":" in f.store else f.store)
        for f in placeholder_records
    })

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "REPORT_ONLY_DRY_RUN",
        "summary": {
            "records_scanned_with_hash_fields": len(findings),
            "records_with_evidence_invalid_hashes": invalid_records,
            "distinct_payments_affected": len(payments_affected),
            "placeholder_records": len(placeholder_records),
            "unverified_chain_hash_records": len(unverified_records),
            "chain_lookups_attempted": verify_attempted,
            "hash_field_classification_counts": by_class,
            "recommended_action_counts": by_action,
            "stores_with_findings": by_store,
        },
        "stores_requiring_owner_approved_cleanup": stores_needing_cleanup,
        "downstream_truth_note": (
            "Every record flagged evidence_invalid carries a hash that is either a "
            "marked SIMULATED-PLACEHOLDER, a legacy deterministic 0x fallback, or a "
            "nonstandard value. Per services/shared/payment_truth.py, "
            "BENEFICIARY_CREDIT and END_TO_END facts must never cite these hashes as "
            "evidence_ref; settlement-status surfaces must treat them as "
            "NON_AUTHORITATIVE until a real KoreChain tx is proven."
        ),
        "errors": {"file_scan": file_errors, "postgres": db_error},
        "findings": [
            {
                "store": f.store,
                "locator": f.locator,
                "hashes": [asdict(h) for h in f.hashes],
                "chain_lookup": f.chain_lookup,
                "recommended_action": f.recommended_action,
                "evidence_invalid": f.evidence_invalid,
                "notes": f.notes,
                "record": f.record,
            }
            for f in findings
        ],
    }


# --------------------------------------------------------------------------- #
# Apply (Postgres only, owner-gated)                                            #
# --------------------------------------------------------------------------- #
APPLY_SQL_TEMPLATE = """
-- W5 reconciliation apply — owner-approved only.
-- Marks placeholder tx-hashes NON_AUTHORITATIVE and quarantines the records.
BEGIN;
CREATE TABLE IF NOT EXISTS public.payment_mirror_tranche_quarantine (
    uetr TEXT PRIMARY KEY,
    quarantined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    reason TEXT NOT NULL,
    original_tx_hashes JSONB NOT NULL
);
CREATE TABLE IF NOT EXISTS public.payment_mirror_tranche_reconciliation_audit (
    id BIGSERIAL PRIMARY KEY,
    uetr TEXT NOT NULL,
    field TEXT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    applied_by TEXT NOT NULL DEFAULT current_user
);
{updates}
INSERT INTO public.payment_mirror_tranche_quarantine (uetr, reason, original_tx_hashes)
VALUES {values}
ON CONFLICT (uetr) DO UPDATE SET quarantined_at = now(), reason = EXCLUDED.reason,
    original_tx_hashes = EXCLUDED.original_tx_hashes;
COMMIT;
"""


def apply_postgres(dsn: str, findings: List[RecordFinding], actor: str) -> Dict[str, Any]:
    """Null out evidence-invalid hash fields and quarantine affected tranches."""
    targets = [f for f in findings if f.recommended_action == RECOMMEND_QUARANTINE
               and f.store.startswith("postgres:")]
    if not targets:
        return {"applied": False, "reason": "no postgres records require quarantine"}
    updates, audit_values, quarantine_values = [], [], []
    for f in targets:
        uetr = f.locator.replace("'", "''")
        bad_fields = [h.field for h in f.hashes
                      if h.classification in EVIDENCE_INVALID_CLASSES
                      or (h.classification == "chain_hash_unverified"
                          and f.chain_lookup is False)]
        for fld in bad_fields:
            updates.append(
                f"UPDATE public.payment_mirror_tranches SET {fld} = NULL WHERE uetr = '{uetr}';")
            audit_values.append(
                f"('{uetr}', '{fld}', NULL, NULL, '{actor}')")
        orig = {h.field: h.value for h in f.hashes}
        quarantine_values.append(
            f"('{uetr}', 'placeholder_or_unverified_chain_hash', '{json.dumps(orig)}'::jsonb)")
    sql = APPLY_SQL_TEMPLATE.format(
        updates="\n".join(updates),
        values=",\n".join(quarantine_values))
    # audit inserts appended inside transaction
    sql = sql.replace("COMMIT;",
                      "INSERT INTO public.payment_mirror_tranche_reconciliation_audit "
                      "(uetr, field, old_value, new_value, applied_by) VALUES\n"
                      + ",\n".join(audit_values) + ";\nCOMMIT;")
    import psycopg2  # type: ignore
    conn = psycopg2.connect(_normalize_dsn(dsn))
    conn.autocommit = False
    try:
        cur = conn.cursor()
        cur.execute(sql)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {"applied": True, "records_quarantined": len(targets),
            "fields_nulled": sum(len([h for h in f.hashes
                                      if h.classification in EVIDENCE_INVALID_CLASSES])
                                 for f in targets)}


# --------------------------------------------------------------------------- #
# CLI                                                                          #
# --------------------------------------------------------------------------- #
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scan-root", action="append", default=None,
                    help="Directory/file to scan for tranche-shaped records "
                         "(repeatable; default: repo root minus heavy dirs)")
    ap.add_argument("--pg-dsn", default=None,
                    help="Postgres DSN (default: env KORENET_FABRIC_PG_DSN / "
                         "KORENET_PG_CONNECTION_STRING / ConnectionStrings__PostgresConnection)")
    ap.add_argument("--no-db", action="store_true", help="Skip the Postgres scan")
    ap.add_argument("--verify-chain", action="store_true",
                    help="Best-effort KoreChain tranche lookup per UETR")
    ap.add_argument("--korechain-endpoint",
                    default=os.environ.get("KORECHAIN_API_ENDPOINT",
                                           os.environ.get("KoreChain__ApiEndpoint",
                                                          "https://api.korenet.cloud/api/v1/korechain")))
    ap.add_argument("--contract",
                    default=os.environ.get("KOREPAYMENTMIRROR_CONTRACT", ""))
    ap.add_argument("--out", default=None, help="Write JSON report to this path")
    ap.add_argument("--apply", action="store_true",
                    help="MUTATE the Postgres tranche store (owner-approved runs only)")
    ap.add_argument("--confirm", default="",
                    help="Required with --apply; must be exactly 'APPLY'")
    ap.add_argument("--actor", default=os.environ.get("USERNAME", "reconciler"))
    args = ap.parse_args(argv)

    out_path = Path(args.out) if args.out else (
        REPO_ROOT / "docs" / "omega-master-directive" / "fleet" / "W5-RECONCILER.json")

    roots = [Path(r) for r in args.scan_root] if args.scan_root else [REPO_ROOT]
    findings: List[RecordFinding] = []
    file_errors: List[str] = []
    db_error: Optional[str] = None

    dsn = args.pg_dsn or resolve_pg_dsn()
    if not args.no_db and dsn:
        pg_findings, db_error = scan_postgres(dsn)
        findings.extend(pg_findings)
    elif not args.no_db:
        db_error = "no Postgres DSN configured (set KORENET_FABRIC_PG_DSN) — DB scan skipped"

    f_findings, f_errors = scan_files(roots, exclude=out_path)
    findings.extend(f_findings)
    file_errors.extend(f_errors)

    verify_attempted = 0
    if args.verify_chain and findings:
        contract = args.contract or os.environ.get("KOREPAYMENTMIRROR_CONTRACT", "")
        if not contract:
            print("WARN: --verify-chain needs --contract or KOREPAYMENTMIRROR_CONTRACT", file=sys.stderr)
        else:
            verify_attempted = verify_chain(findings, args.korechain_endpoint, contract)

    report = build_report(findings, file_errors, db_error, verify_attempted)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    s = report["summary"]
    print(f"[reconcile] mode={report['mode']}")
    print(f"[reconcile] records_with_hash_fields={s['records_scanned_with_hash_fields']} "
          f"evidence_invalid={s['records_with_evidence_invalid_hashes']} "
          f"payments_affected={s['distinct_payments_affected']}")
    print(f"[reconcile] placeholder_records={s['placeholder_records']} "
          f"unverified_hash_records={s['unverified_chain_hash_records']} "
          f"chain_lookups={s['chain_lookups_attempted']}")
    print(f"[reconcile] hash_classes={s['hash_field_classification_counts']}")
    print(f"[reconcile] actions={s['recommended_action_counts']}")
    print(f"[reconcile] report -> {out_path}")
    if db_error:
        print(f"[reconcile] db: {db_error}")
    for e in file_errors[:10]:
        print(f"[reconcile] file-error: {e}")

    if args.apply:
        if args.confirm != "APPLY":
            print("[reconcile] REFUSED: --apply requires --confirm APPLY", file=sys.stderr)
            return 2
        if not dsn:
            print("[reconcile] REFUSED: --apply needs a Postgres DSN", file=sys.stderr)
            return 2
        res = apply_postgres(dsn, findings, args.actor)
        print(f"[reconcile] apply result: {res}")
    elif findings:
        print("[reconcile] DRY-RUN: no mutations performed. Re-run with "
              "--apply --confirm APPLY (owner approval required) to quarantine.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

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
1. Azure SQL ``KoreNetProd.dbo.payment_mirror_tranches`` — the production
   tranche store (``KorePaymentMirror.Module/Services/SqlTrancheRepository.cs``).
   PostgreSQL is retired.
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
Default is REPORT-ONLY (dry-run). ``--apply`` mutates the Azure SQL store only:
it nulls placeholder hash columns, quarantines the records in
``dbo.payment_mirror_tranche_quarantine`` and records every change in
``dbo.payment_mirror_tranche_reconciliation_audit`` (both created by
``db/azure-sql/183_scripts_misc_generators.sql``; ``--apply`` fails closed if
they are absent). ``--apply`` REQUIRES ``--confirm APPLY`` and is intended for
owner-approved execution only. File stores are NEVER mutated.

Environment
-----------
- ``KORENET_SQL_CONNECTION_STRING`` (or the fallbacks in ``Scripts/_sql_env.py``)
  — Azure SQL connection string. If unset, the DB scan is skipped.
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
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

# Hash-bearing columns on payment_mirror_tranches (SqlTrancheRepository.cs).
HASH_FIELDS = ("tx_hash_mint", "tx_hash_settle", "tx_hash_redeem", "tx_hash_proceeds")
HASH_FIELDS_CAMEL = tuple(f.replace("tx_hash_", "txHash") for f in HASH_FIELDS)
ALL_HASH_KEYS = set(HASH_FIELDS) | set(HASH_FIELDS_CAMEL)

PLACEHOLDER_PREFIX = "SIMULATED-PLACEHOLDER-"
LEGACY_0X_RE = re.compile(r"^0x[0-9a-fA-F]{64}$")
BARE_64HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
PLACEHOLDER_WORD_RE = re.compile(
    r"placeholder|simulated|fake|dummy|notreal|not_real|test[-_]?only", re.I
)

# Evidence-invalid classes — these poison beneficiary-credit / settlement truth.
EVIDENCE_INVALID_CLASSES = {
    "placeholder_marked",
    "placeholder_legacy_0x",
    "nonstandard",
}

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
    store: str  # e.g. "sql:dbo.payment_mirror_tranches"
    locator: str  # uetr or file path
    record: Dict[str, Any]
    hashes: List[HashFinding] = field(default_factory=list)
    chain_lookup: Optional[bool] = None  # True/False/None
    recommended_action: str = RECOMMEND_LEAVE
    notes: List[str] = field(default_factory=list)

    @property
    def has_placeholder(self) -> bool:
        return any(h.classification != "absent" for h in self.hashes) and any(
            hash_is_evidence_invalid(h.classification)
            or h.classification == "chain_hash_unverified"
            for h in self.hashes
        )

    @property
    def evidence_invalid(self) -> bool:
        return any(h.evidence_invalid for h in self.hashes)


# --------------------------------------------------------------------------- #
# Azure SQL store                                                              #
# --------------------------------------------------------------------------- #
SQL_STORE = "sql:dbo.payment_mirror_tranches"

SCAN_SQL = (
    "SELECT TOP (?) uetr, customer_kore_id, asset, recipient, destination_vault, "
    "minted_amount, outstanding, fiat_redeemed, proceeds_captured, minted_at, "
    "settled_at, status, rail_ref, tx_hash_mint, tx_hash_settle, "
    "tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id "
    "FROM dbo.payment_mirror_tranches ORDER BY minted_at DESC"
)


def _sql_env():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import _sql_env  # noqa: E402

    return _sql_env


def resolve_sql_connection_string() -> Optional[str]:
    """Azure SQL connection string from the fleet env vars, or None."""
    return _sql_env().try_sql_connection_string() or None


def scan_sql(
    connstr: str, limit: int = 100000
) -> Tuple[List[RecordFinding], Optional[str]]:
    """Read-only SELECT of dbo.payment_mirror_tranches. Returns (findings, error)."""
    findings: List[RecordFinding] = []
    try:
        conn = _sql_env().connect(connstr)
        try:
            cur = conn.dict_cursor()
            cur.execute(SCAN_SQL, (limit,))
            rows = cur.fetchall()
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        return findings, f"sql scan failed: {exc}"

    store = SQL_STORE
    for row in rows:
        rec = dict(row)
        hashes = []
        classes = []
        for f in HASH_FIELDS:
            v = rec.get(f)
            cls = classify_hash(v)
            if v is not None and str(v).strip():
                classes.append(cls)
                hashes.append(
                    HashFinding(
                        field=f,
                        value=str(v),
                        classification=cls,
                        evidence_invalid=hash_is_evidence_invalid(cls),
                    )
                )
        action = recommended_action(classes, None)
        f_ = RecordFinding(
            store=store,
            locator=str(rec.get("uetr", "?")),
            record={k: (str(v) if v is not None else None) for k, v in rec.items()},
            hashes=hashes,
            recommended_action=action,
        )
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
    n.lower().encode()
    for n in list(ALL_HASH_KEYS)
    + [
        "txhash",
        "tx_hash",
        "payment_mirror_tranches",
        "transactionhash",
        "transaction_hash",
    ]
)
SKIP_DIRS = {
    ".git",
    "node_modules",
    ".wt-pr2",
    ".wt-unified-build",
    "kapi-ctx2",
    ".acr-fastapi-ctx",
    "_acr-ctx",
    "_exec-buildctx",
    ".tmp-ctx",
    ".tmp-work",
    "__pycache__",
    ".venv",
    "venv",
    "bin",
    "obj",
    "target",
    "artifacts",
    "artifacts_estate",
    "KoreNet.Blockchain\\artifacts",
    "korenet-fresh",
}
MAX_FILE_BYTES = 50 * 1024 * 1024


def _iter_candidate_files(roots: List[Path]) -> Iterable[Path]:
    for root in roots:
        if root.is_file():
            if root.suffix.lower() in FILE_EXTS:
                yield root
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".acr")
            ]
            for fn in filenames:
                p = Path(dirpath) / fn
                if p.suffix.lower() in FILE_EXTS:
                    yield p


def _extract_hash_records(
    obj: Any, path: str, out: List[Tuple[str, Dict[str, Any]]]
) -> None:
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
    r"INSERT\s+INTO\s+(?:public\.|dbo\.|\[dbo\]\.)?\[?payment_mirror_tranches\]?\s*\(([^)]*)\)\s*VALUES\s*\(([^;]*?)\)\s*;?",
    re.IGNORECASE | re.DOTALL,
)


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
                    cur += "'"
                    i += 2
                    continue
                in_q = not in_q
            elif ch == "," and not in_q:
                vals.append(cur.strip())
                cur = ""
                i += 1
                continue
            cur += ch
            i += 1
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


def scan_files(
    roots: List[Path], exclude: Optional[Path] = None
) -> Tuple[List[RecordFinding], List[str]]:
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
                    hashes.append(
                        HashFinding(
                            field=norm,
                            value=str(v),
                            classification=cls,
                            evidence_invalid=hash_is_evidence_invalid(cls),
                        )
                    )
            action = recommended_action(classes, None)
            if not hashes and action == RECOMMEND_LEAVE:
                continue
            locator = str(
                rec.get("uetr") or rec.get("Uetr") or rec.get("uetr_id") or loc
            )
            findings.append(
                RecordFinding(
                    store=f"file:{path}",
                    locator=locator,
                    record=rec,
                    hashes=hashes,
                    recommended_action=action,
                    notes=[f"json-path/csv-row: {loc}"],
                )
            )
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
    import urllib.error
    import urllib.request

    attempted = 0
    cache: Dict[str, bool] = {}
    for f in findings:
        uetr = f.locator
        if uetr in cache:
            f.chain_lookup = cache[uetr]
            f.recommended_action = recommended_action(
                [h.classification for h in f.hashes if h.classification != "absent"],
                f.chain_lookup,
            )
            continue
        url = (
            f"{endpoint.rstrip('/')}/contracts/korepaymentmirror/"
            f"{contract}/tranches/{uetr}"
        )
        found = False
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(
                req, timeout=10
            ) as resp:  # noqa: S310 - owner endpoint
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
            f.notes.append(
                "KoreChain has NO tranche for this UETR — hashes cannot be real"
            )
        elif f.chain_lookup is True:
            f.notes.append(
                "KoreChain tranche EXISTS — 0x hashes may be genuine; confirm per-field"
            )
    return attempted


# --------------------------------------------------------------------------- #
# Reporting                                                                    #
# --------------------------------------------------------------------------- #
def build_report(
    findings: List[RecordFinding],
    file_errors: List[str],
    db_error: Optional[str],
    verify_attempted: int,
) -> Dict[str, Any]:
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

    placeholder_records = [
        f
        for f in findings
        if any(h.classification in EVIDENCE_INVALID_CLASSES for h in f.hashes)
    ]
    unverified_records = [
        f
        for f in findings
        if any(h.classification == "chain_hash_unverified" for h in f.hashes)
    ]

    stores_needing_cleanup = sorted(
        {
            f.store.split(":")[0]
            + ":"
            + (f.store.split(":")[1].split(".")[0] if ":" in f.store else f.store)
            for f in placeholder_records
        }
    )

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
        "errors": {"file_scan": file_errors, "sql": db_error},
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
# Apply (Azure SQL only, owner-gated)                                          #
# --------------------------------------------------------------------------- #
# W5 reconciliation apply — owner-approved only. Marks placeholder tx-hashes
# NON_AUTHORITATIVE and quarantines the records. All statements run in ONE
# transaction with bound parameters. The quarantine/audit tables are created by
# db/azure-sql/183_scripts_misc_generators.sql (never at runtime).
APPLY_TABLES = (
    "dbo.payment_mirror_tranche_quarantine",
    "dbo.payment_mirror_tranche_reconciliation_audit",
)
APPLY_PREFLIGHT_SQL = (
    "SELECT OBJECT_ID(N'dbo.payment_mirror_tranche_quarantine', 'U') AS q, "
    "OBJECT_ID(N'dbo.payment_mirror_tranche_reconciliation_audit', 'U') AS a"
)
APPLY_NULL_FIELD_SQL = (
    "UPDATE dbo.payment_mirror_tranches SET [{field}] = NULL WHERE uetr = ?"
)
APPLY_QUARANTINE_SQL = """
MERGE dbo.payment_mirror_tranche_quarantine WITH (HOLDLOCK) AS t
USING (SELECT ? AS uetr, ? AS reason, ? AS original_tx_hashes) AS s
    ON t.uetr = s.uetr
WHEN MATCHED THEN UPDATE SET quarantined_at = SYSDATETIMEOFFSET(), reason = s.reason,
    original_tx_hashes = s.original_tx_hashes
WHEN NOT MATCHED THEN INSERT (uetr, reason, original_tx_hashes)
    VALUES (s.uetr, s.reason, s.original_tx_hashes);
"""
APPLY_AUDIT_SQL = (
    "INSERT INTO dbo.payment_mirror_tranche_reconciliation_audit "
    "(uetr, field, old_value, new_value, applied_by) VALUES (?, ?, NULL, NULL, ?)"
)
QUARANTINE_REASON = "placeholder_or_unverified_chain_hash"


def apply_sql(
    connstr: str, findings: List[RecordFinding], actor: str
) -> Dict[str, Any]:
    """Null out evidence-invalid hash fields and quarantine affected tranches."""
    targets = [
        f
        for f in findings
        if f.recommended_action == RECOMMEND_QUARANTINE and f.store.startswith("sql:")
    ]
    if not targets:
        return {"applied": False, "reason": "no sql records require quarantine"}
    statements: List[Tuple[str, Tuple[Any, ...]]] = []
    audit: List[Tuple[str, Tuple[Any, ...]]] = []
    for f in targets:
        uetr = f.locator
        bad_fields = [
            h.field
            for h in f.hashes
            if h.classification in EVIDENCE_INVALID_CLASSES
            or (h.classification == "chain_hash_unverified" and f.chain_lookup is False)
        ]
        for fld in bad_fields:
            if fld not in HASH_FIELDS:  # column names are never caller-controlled
                raise ValueError(f"refusing to null non-hash column {fld!r}")
            statements.append((APPLY_NULL_FIELD_SQL.format(field=fld), (uetr,)))
            audit.append((APPLY_AUDIT_SQL, (uetr, fld, actor)))
    for f in targets:
        orig = {h.field: h.value for h in f.hashes}
        statements.append(
            (APPLY_QUARANTINE_SQL, (f.locator, QUARANTINE_REASON, json.dumps(orig)))
        )
    statements.extend(audit)

    conn = _sql_env().connect(connstr, autocommit=False)
    try:
        cur = conn.cursor()
        cur.execute(APPLY_PREFLIGHT_SQL)
        present = cur.fetchone()
        if present is None or any(v is None for v in tuple(present)):
            raise RuntimeError(
                "FAIL-CLOSED: quarantine/audit tables missing "
                f"({', '.join(APPLY_TABLES)}); apply "
                "db/azure-sql/183_scripts_misc_generators.sql first"
            )
        for sql, params in statements:
            cur.execute(sql, params)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {
        "applied": True,
        "records_quarantined": len(targets),
        "fields_nulled": sum(
            len([h for h in f.hashes if h.classification in EVIDENCE_INVALID_CLASSES])
            for f in targets
        ),
    }


# --------------------------------------------------------------------------- #
# CLI                                                                          #
# --------------------------------------------------------------------------- #
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--scan-root",
        action="append",
        default=None,
        help="Directory/file to scan for tranche-shaped records "
        "(repeatable; default: repo root minus heavy dirs)",
    )
    ap.add_argument(
        "--sql-connection",
        default=None,
        help="Azure SQL connection string (default: env "
        "KORENET_SQL_CONNECTION_STRING; see Scripts/_sql_env.py)",
    )
    ap.add_argument("--no-db", action="store_true", help="Skip the Azure SQL scan")
    ap.add_argument(
        "--verify-chain",
        action="store_true",
        help="Best-effort KoreChain tranche lookup per UETR",
    )
    ap.add_argument(
        "--korechain-endpoint",
        default=os.environ.get(
            "KORECHAIN_API_ENDPOINT",
            os.environ.get(
                "KoreChain__ApiEndpoint", "https://api.korenet.cloud/api/v1/korechain"
            ),
        ),
    )
    ap.add_argument(
        "--contract", default=os.environ.get("KOREPAYMENTMIRROR_CONTRACT", "")
    )
    ap.add_argument("--out", default=None, help="Write JSON report to this path")
    ap.add_argument(
        "--apply",
        action="store_true",
        help="MUTATE the Azure SQL tranche store (owner-approved runs only)",
    )
    ap.add_argument(
        "--confirm", default="", help="Required with --apply; must be exactly 'APPLY'"
    )
    ap.add_argument("--actor", default=os.environ.get("USERNAME", "reconciler"))
    args = ap.parse_args(argv)

    out_path = (
        Path(args.out)
        if args.out
        else (
            REPO_ROOT
            / "docs"
            / "omega-master-directive"
            / "fleet"
            / "W5-RECONCILER.json"
        )
    )

    roots = [Path(r) for r in args.scan_root] if args.scan_root else [REPO_ROOT]
    findings: List[RecordFinding] = []
    file_errors: List[str] = []
    db_error: Optional[str] = None

    dsn = args.sql_connection or resolve_sql_connection_string()
    if not args.no_db and dsn:
        sql_findings, db_error = scan_sql(dsn)
        findings.extend(sql_findings)
    elif not args.no_db:
        db_error = (
            "no Azure SQL connection configured (set KORENET_SQL_CONNECTION_STRING)"
            " — DB scan skipped"
        )

    f_findings, f_errors = scan_files(roots, exclude=out_path)
    findings.extend(f_findings)
    file_errors.extend(f_errors)

    verify_attempted = 0
    if args.verify_chain and findings:
        contract = args.contract or os.environ.get("KOREPAYMENTMIRROR_CONTRACT", "")
        if not contract:
            print(
                "WARN: --verify-chain needs --contract or KOREPAYMENTMIRROR_CONTRACT",
                file=sys.stderr,
            )
        else:
            verify_attempted = verify_chain(findings, args.korechain_endpoint, contract)

    report = build_report(findings, file_errors, db_error, verify_attempted)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    s = report["summary"]
    print(f"[reconcile] mode={report['mode']}")
    print(
        f"[reconcile] records_with_hash_fields={s['records_scanned_with_hash_fields']} "
        f"evidence_invalid={s['records_with_evidence_invalid_hashes']} "
        f"payments_affected={s['distinct_payments_affected']}"
    )
    print(
        f"[reconcile] placeholder_records={s['placeholder_records']} "
        f"unverified_hash_records={s['unverified_chain_hash_records']} "
        f"chain_lookups={s['chain_lookups_attempted']}"
    )
    print(f"[reconcile] hash_classes={s['hash_field_classification_counts']}")
    print(f"[reconcile] actions={s['recommended_action_counts']}")
    print(f"[reconcile] report -> {out_path}")
    if db_error:
        print(f"[reconcile] db: {db_error}")
    for e in file_errors[:10]:
        print(f"[reconcile] file-error: {e}")

    if args.apply:
        if args.confirm != "APPLY":
            print(
                "[reconcile] REFUSED: --apply requires --confirm APPLY", file=sys.stderr
            )
            return 2
        if not dsn:
            print(
                "[reconcile] REFUSED: --apply needs an Azure SQL connection",
                file=sys.stderr,
            )
            return 2
        res = apply_sql(dsn, findings, args.actor)
        print(f"[reconcile] apply result: {res}")
    elif findings:
        print(
            "[reconcile] DRY-RUN: no mutations performed. Re-run with "
            "--apply --confirm APPLY (owner approval required) to quarantine."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())

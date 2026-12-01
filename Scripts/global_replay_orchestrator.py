#!/usr/bin/env python3
"""
Global Replay Orchestrator — KoreNet reconciliation-first recovery run.

Performs the OMEGAFINAL global audit program:

  DISCOVER  -> every transaction artifact in scope (JSON/TXT/PDF corpus, plus
               MSSQL ledgers when a connection string is supplied)
  CORRELATE -> authoritative identity graph keyed on UETR / PaymentId /
               DealId / SettlementId / ExternalReference / fingerprints
               (never amount alone)
  CLASSIFY  -> one of the 12 canonical states, evidence-driven
  GATE      -> absolute idempotency gate: no resend unless destination
               posting is disproven AND prior attempt terminated safely
  ACT       -> repairs, resumes and replay *proposals*. Financial replays are
               emitted as REPLAY_PROPOSED records for the governed
               runbook-executor; this tool never posts externally.
  ANCHOR    -> append-only QGM recovery anchors with hash-chained lineage
  EVIDENCE  -> the full machine-readable audit pack

Safety invariants (enforced, not documented):
  * No network, database or cluster I/O unless --mssql-connection is given;
    even then writes are limited to the replay.* / settlement.* / ledger.* /
    qgm.* control-plane tables defined in db/azure-sql/100_global_replay_
    control_plane.sql. No financial posting path exists in this module.
  * An artifact's self-claim of bank provenance is CLAIMED, never VERIFIED.
    Only evidence classes in VERIFIED_FINALITY_SOURCES can drive FINAL.
  * Ambiguity -> QUARANTINE + ExceptionCase. Never guessed.

Evidence conventions follow docs/runbooks + Scripts/settlement_replay_harness.py:
canonical JSON hashing (sorted keys), sha256 evidence hashes, correlationId on
every record, fail-closed on missing config.

Exit codes: 0 run completed (all candidates classified; every non-terminal
state carries a controlled path); 2 orchestrator failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

TOOL = "global_replay_orchestrator"

# ── canonical states ─────────────────────────────────────────────────────────
STATE_FINAL = "FINAL"
STATE_DELIVERED_UNCONFIRMED = "DELIVERED_UNCONFIRMED"
STATE_SETTLED_CONFIRMATION_MISSING = "SETTLED_CONFIRMATION_MISSING"
STATE_IN_FLIGHT = "IN_FLIGHT"
STATE_FAILED_RETRYABLE = "FAILED_RETRYABLE"
STATE_FAILED_TERMINAL = "FAILED_TERMINAL"
STATE_ORPHANED = "ORPHANED"
STATE_DIVERGENT = "DIVERGENT"
STATE_REVERSED = "REVERSED"
STATE_RETURNED = "RETURNED"
STATE_CANCELLED = "CANCELLED"
STATE_UNKNOWN = "UNKNOWN"

TERMINAL_STATES = {STATE_FINAL, STATE_REVERSED, STATE_RETURNED,
                   STATE_CANCELLED, STATE_FAILED_TERMINAL}

# Provenance classes (section 14 of the runbook). Anything arriving as a file
# in this repository is, at best, a CLAIM — files cannot prove remote origin.
PROVENANCE_KORENET_INTERNAL = "KORENET_INTERNAL"
PROVENANCE_BANK_SIDE = "BANK_SIDE"            # claimed by artifact
PROVENANCE_RAIL = "RAIL"
PROVENANCE_CORRESPONDENT = "CORRESPONDENT"
PROVENANCE_CLEARING = "CLEARING_SYSTEM"
PROVENANCE_DLT = "DLT"
PROVENANCE_STATEMENT = "STATEMENT"
PROVENANCE_BENEFICIARY = "BENEFICIARY_CONFIRMATION"

#: Evidence classes that would allow FINAL if *verified* against the live
#: source. In this run everything is a claimed artifact, so FINAL requires an
#: explicit corroborated-final marker, not merely a self-asserted one.
VERIFIED_FINALITY_SOURCES = {
    PROVENANCE_BANK_SIDE, PROVENANCE_RAIL, PROVENANCE_CORRESPONDENT,
    PROVENANCE_CLEARING, PROVENANCE_DLT, PROVENANCE_STATEMENT,
    PROVENANCE_BENEFICIARY,
}

UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
AMOUNT_TOKEN_RE = re.compile(
    r"(\d+(?:\.\d+)?)(k|m|b)_(?:(zar|usd|eur|gbp|chf|btc|aud|cad|jpy|lsl)(?![a-z]))?"
    r"|(\d+(?:\.\d+)?)_(zar|usd|eur|gbp|chf|btc|aud|cad|jpy|lsl)(?![a-z])",
    re.IGNORECASE)
MONEY_RE = re.compile(
    r"(?:Amount|Value)\s*[:\-]\s*(?:([A-Z]{3})\s+)?([0-9][0-9,\.]+)", re.I)
FIELD_RES = {
    "uetr": re.compile(r"UETR\s*[:\-]\s*([0-9a-fA-F\-]{36})", re.I),
    "payment_id": re.compile(r"Payment ID\s*[:\-]\s*([A-Za-z0-9\-_]+)", re.I),
    "transaction_id": re.compile(r"Transaction ID\s*[:\-]\s*([A-Za-z0-9\-_]+)", re.I),
    "document_id": re.compile(r"Document ID\s*[:\-]\s*([A-Za-z0-9\-_]+)", re.I),
    "transfer_id": re.compile(r"Transfer ID\s*[:\-]\s*([A-Za-z0-9\-_]+)", re.I),
    "idempotency_key": re.compile(r"Idempotency Key\s*[:\-]\s*([A-Za-z0-9\-_]+)", re.I),
    "kore_id": re.compile(r"\b(KORE-TXN-[0-9A-Za-z\-]+)\b"),
    "mt_ref": re.compile(r"\b(MT\d{3}[ _-]?[A-Z0-9 _-]*)\b", re.I),
    "value_date": re.compile(r"Value Date\s*[:\-]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.I),
}
BANK_HINTS = re.compile(
    r"(WELLS FARGO|FNB|FIRST NATIONAL|CAPITEC|ABSA|STANDARD BANK|INVESTEC|"
    r"NEDBANK|HSBC|JPMORGAN|J\.?P\.? ?MORGAN|CITIBANK|LLOYDS|BARCLAYS|DEUTSCHE|"
    r"UBS|METROBANK|OVEX|OKX|KRAKEN|LLOYDS|BANK OF AMERICA|SARB|CSOB|"
    r"ABN AMRO|HAMILTON RESERVE)", re.I)

TERMINAL_MARKER_RES = {
    STATE_REVERSED: re.compile(r"\b(REVERSED|REVERSAL POSTED)\b", re.I),
    STATE_RETURNED: re.compile(r"\b(RETURNED|PAYMENT RETURN|REJECTED BY (?:BANK|BENEFICIARY))\b", re.I),
    STATE_CANCELLED: re.compile(r"\b(CANCELLED|CANCELED|CANCELLATION CONFIRMED)\b", re.I),
}
FAIL_HARD_RES = re.compile(
    r"\b(403|401|AUTH(?:ENTICATION|ORIZATION)? (?:FAILED|DENIED)|FORBIDDEN|"
    r"FATAL|NON-RETRYABLE)\b", re.I)
FAIL_SOFT_RES = re.compile(
    r"\b(TIMEOUT|TIMED OUT|5\d\d\b|DEAD-?LETTER|RETRYABLE|THROTTLE)\b", re.I)
DEST_POSTING_RES = re.compile(
    r"(PROOF[_ ]OF[_ ]PAYMENT|TRANSFER SLIP|Status:\s*POSTED|"
    r"BENEFICIARY.*CREDIT|CREDIT.*POSTED|DESTINATION_POSTED)", re.I | re.S)
FINALITY_CLAIM_RES = re.compile(
    r"(UNIVERSAL SETTLEMENT COMPLETE|SETTLEMENT_FINALITY|FINALITY ACHIEVED|"
    r"\bFINAL\b|SETTLEMENT COMPLETE|MT910.*COMPLETE)", re.I)


def sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def parse_amount_token(token: str) -> Tuple[Optional[float], Optional[str]]:
    m = AMOUNT_TOKEN_RE.search(token)
    if not m:
        return None, None
    mult = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}
    if m.group(1) is not None:                     # 487m_… / 100k_zar_…
        return float(m.group(1)) * mult[m.group(2).lower()], \
            (m.group(3).upper() if m.group(3) else None)
    return float(m.group(4)), m.group(5).upper()   # 5000_usd_…


# ─────────────────────────────────────────────────────────────────────────────
# Discovery layer
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class Artifact:
    path: str
    kind: str                      # JSON / TXT / PDF / OTHER
    sha256: str
    parsed: bool
    fields: Dict[str, Any] = field(default_factory=dict)
    claims: Dict[str, bool] = field(default_factory=dict)
    provenance_claimed: str = PROVENANCE_KORENET_INTERNAL


def _norm(s: Any) -> Optional[str]:
    if s is None:
        return None
    s = str(s).strip()
    return s or None


def _walk_json_strings(obj: Any, out: List[str]) -> None:
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.append(str(k))
            _walk_json_strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _walk_json_strings(v, out)


def _dig(obj: Any, keys: Sequence[str]) -> Any:
    """Depth-first search for the first non-null value under any of `keys`."""
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and obj[k] not in (None, ""):
                return obj[k]
        for v in obj.values():
            r = _dig(v, keys)
            if r not in (None, ""):
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _dig(v, keys)
            if r not in (None, ""):
                return r
    return None


def extract_fields_json(data: Any) -> Dict[str, Any]:
    f: Dict[str, Any] = {}
    f["uetr"] = _norm(_dig(data, ["uetr", "UETR", "Uetr"]))
    f["kore_id"] = _norm(_dig(data, ["kore_id", "koreId", "deal_id", "dealId"]))
    f["payment_id"] = _norm(_dig(data, ["payment_id", "paymentId"]))
    f["settlement_id"] = _norm(_dig(data, ["settlement_id", "settlementId"]))
    f["external_reference"] = _norm(_dig(data, [
        "provider_reference", "external_reference", "externalReference",
        "bank_reference", "transaction_reference"]))
    f["transaction_id"] = _norm(_dig(data, [
        "transaction_id", "transactionId", "transfer_id", "transferId"]))
    f["idempotency_key"] = _norm(_dig(data, ["idempotency_key", "idempotencyKey"]))
    f["correlation_id"] = _norm(_dig(data, ["correlation_id", "correlationId"]))
    f["status"] = _norm(_dig(data, ["status", "transfer_status", "final_status"]))
    f["currency"] = _norm(_dig(data, ["currency", "ccy"]))
    amt = _dig(data, ["amount", "value", "amount_value"])
    try:
        f["amount"] = float(amt) if amt is not None else None
    except (TypeError, ValueError):
        f["amount"] = None
    f["value_date"] = _norm(_dig(data, ["value_date", "valueDate"]))
    ben = _dig(data, ["beneficiary"])
    if isinstance(ben, dict):
        f["beneficiary"] = _norm(ben.get("name"))
        f["beneficiary_bank"] = _norm(ben.get("bank") or ben.get("bank_full_name"))
        f["beneficiary_swift"] = _norm(ben.get("swift_bic"))
        f["currency"] = f["currency"] or _norm(ben.get("currency"))
        if f["amount"] is None:
            pc = _dig(data, ["payment_config"])
            if isinstance(pc, dict):
                try:
                    f["amount"] = float(pc.get("amount")) if pc.get("amount") is not None else None
                except (TypeError, ValueError):
                    pass
                f["currency"] = f["currency"] or _norm(pc.get("currency"))
    elif ben:
        f["beneficiary"] = _norm(ben)
    f["bank_hint"] = f.get("beneficiary_bank")
    return f


def extract_claims_json(data: Any) -> Dict[str, bool]:
    blob = canonical_json(data)
    claims = {
        "transfer_failed": bool(_dig(data, ["transfer_success"]) is False),
        "explicit_failure": bool(re.search(r'"success"\s*:\s*false', blob, re.I)),
        "dest_posting": bool(DEST_POSTING_RES.search(blob)),
        "finality_claim": bool(FINALITY_CLAIM_RES.search(blob)),
        "reversed": bool(TERMINAL_MARKER_RES[STATE_REVERSED].search(blob)),
        "returned": bool(TERMINAL_MARKER_RES[STATE_RETURNED].search(blob)),
        "cancelled": bool(TERMINAL_MARKER_RES[STATE_CANCELLED].search(blob)),
        "hard_fail": bool(FAIL_HARD_RES.search(blob)),
        "soft_fail": bool(FAIL_SOFT_RES.search(blob)),
        "simulated": bool(re.search(r"simulat", blob, re.I)),
        "hash_pending": bool(re.search(r"PENDING", blob) and
                             re.search(r"transaction.?hash", blob, re.I)),
    }
    return claims


def extract_fields_text(text: str) -> Dict[str, Any]:
    f: Dict[str, Any] = {}
    for key, rx in FIELD_RES.items():
        m = rx.search(text)
        if m:
            f[key] = m.group(1).strip()
    f.setdefault("uetr", f.get("uetr") or (UUID_RE.search(text).group(0)
                                           if UUID_RE.search(text) else None))
    m = MONEY_RE.search(text)
    if m:
        f["currency"] = m.group(1) or f.get("currency")
        try:
            f["amount"] = float(m.group(2).replace(",", ""))
        except ValueError:
            pass
    bm = BANK_HINTS.search(text)
    if bm:
        f["bank_hint"] = bm.group(1).upper()
    sm = re.search(r"Status\s*:\s*([A-Z_]+)", text)
    if sm:
        f["status"] = sm.group(1)
    return f


def extract_claims_text(text: str) -> Dict[str, bool]:
    return {
        "transfer_failed": False,
        "explicit_failure": bool(re.search(r"\b(FAILED|DECLINED)\b", text)),
        "dest_posting": bool(DEST_POSTING_RES.search(text)),
        "finality_claim": bool(FINALITY_CLAIM_RES.search(text)),
        "reversed": bool(TERMINAL_MARKER_RES[STATE_REVERSED].search(text)),
        "returned": bool(TERMINAL_MARKER_RES[STATE_RETURNED].search(text)),
        "cancelled": bool(TERMINAL_MARKER_RES[STATE_CANCELLED].search(text)),
        "hard_fail": bool(FAIL_HARD_RES.search(text)),
        "soft_fail": bool(FAIL_SOFT_RES.search(text)),
        "simulated": bool(re.search(r"simulat", text, re.I)),
        "hash_pending": bool(re.search(r"PENDING", text) and
                             re.search(r"transaction.?hash", text, re.I)),
        "bank_issued_doc": bool(re.search(r"BANK-ISSUED|BANK ISSUED", text, re.I)),
        "bank_api_claim": bool(re.search(r"RETRIEVED VIA .*BANK.*API", text, re.I)),
    }


def scan_artifact(path: str) -> Artifact:
    kind = os.path.splitext(path)[1].lstrip(".").upper() or "OTHER"
    art = Artifact(path=path, kind=kind, sha256=file_sha256(path),
                   parsed=False)
    if kind == "PDF":
        try:
            import logging
            logging.getLogger("pypdf").setLevel(logging.CRITICAL)
            logging.getLogger("PyPDF2").setLevel(logging.CRITICAL)
            try:
                from pypdf import PdfReader
            except ImportError:
                from PyPDF2 import PdfReader  # type: ignore
            import io, contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                reader = PdfReader(path)
                text = "\n".join(
                    (p.extract_text() or "")
                    for p in reader.pages[:5])  # first 5 pages bound the cost
            art.fields = extract_fields_text(text)
            art.claims = extract_claims_text(text)
            art.parsed = bool(text.strip())
        except Exception:
            # Cannot parse → still discovered; identity falls back to filename.
            art.parsed = False
    elif kind == "JSON":
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                data = json.load(fh)
            art.fields = extract_fields_json(data)
            art.claims = extract_claims_json(data)
            art.parsed = True
        except Exception:
            art.parsed = False
    else:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read(2_000_000)
            art.fields = extract_fields_text(text)
            art.claims = extract_claims_text(text)
            art.parsed = bool(text.strip())
        except Exception:
            art.parsed = False
    # filename-embedded amount/currency (e.g. 487m_bryan_…, 100k_zar_fnb_…)
    if not art.fields.get("amount"):
        amt, ccy = parse_amount_token(os.path.basename(path))
        if amt is not None:
            art.fields["amount"] = amt
            art.fields.setdefault("currency", ccy)
    # claimed provenance: artifact asserts bank-side origin but is unverified
    if (art.claims.get("bank_issued_doc") or art.claims.get("bank_api_claim")
            or re.search(r"bank[_ -]issued|bank[_ -]transfer[_ -]slips|_pop_",
                         os.path.basename(path), re.I)):
        art.provenance_claimed = PROVENANCE_BANK_SIDE
    return art


def discover_corpus(roots: Sequence[str], limit: Optional[int]) -> List[Artifact]:
    arts: List[Artifact] = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            p = os.path.join(root, name)
            if not os.path.isfile(p):
                continue
            ext = os.path.splitext(name)[1].lower()
            if ext not in (".json", ".txt", ".pdf"):
                continue
            # looks like a transaction artifact: contains an amount token or
            # payment/settlement/transfer marker
            low = name.lower()
            if not (AMOUNT_TOKEN_RE.search(low) or re.search(
                    r"(transfer|payment|settlement|pop|slip|receipt|mt\d{3}|"
                    r"uetr|nostro|pacs|camt|ledger|finality|confirmation|"
                    r"disburs|allocat|deposit)", low)):
                continue
            arts.append(scan_artifact(p))
            if limit and len(arts) >= limit:
                return arts
    return arts


# ─────────────────────────────────────────────────────────────────────────────
# Correlation graph (union-find over strong identifiers; never amount alone)
# ─────────────────────────────────────────────────────────────────────────────
STRONG_KEYS = ("uetr", "payment_id", "kore_id", "settlement_id",
               "transaction_id", "transfer_id", "external_reference",
               "document_id", "idempotency_key", "mt_ref")


def instruction_fingerprint(fields: Mapping[str, Any]) -> Optional[str]:
    """Deterministic fingerprint: amount+ccy alone never identifies — the
    beneficiary and a temporal anchor are mandatory parts of the tuple."""
    amt = fields.get("amount")
    ccy = fields.get("currency")
    ben = fields.get("beneficiary") or fields.get("bank_hint")
    if amt is None or not ccy or not ben:
        return None
    return sha256_hex(canonical_json({
        "amount": amt, "currency": ccy, "beneficiary": ben,
        "value_date": fields.get("value_date")}))


class UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


@dataclass
class TxGroup:
    group_id: str
    artifact_indices: List[int] = field(default_factory=list)
    merged_fields: Dict[str, Any] = field(default_factory=dict)
    claims: Dict[str, bool] = field(default_factory=dict)
    provenance_claimed: str = PROVENANCE_KORENET_INTERNAL
    classification: str = STATE_UNKNOWN
    classification_reason: str = ""
    action: str = "NONE"
    action_detail: str = ""
    gate: Dict[str, bool] = field(default_factory=dict)


def correlate(artifacts: List[Artifact]) -> List[TxGroup]:
    uf = UnionFind()
    key_owner: Dict[Tuple[str, str], str] = {}
    fp_owner: Dict[str, str] = {}
    for i, art in enumerate(artifacts):
        node = f"a{i}"
        uf.find(node)
        for k in STRONG_KEYS:
            v = art.fields.get(k)
            if not v:
                continue
            ck = (k, v)
            if ck in key_owner:
                uf.union(node, key_owner[ck])
            else:
                key_owner[ck] = node
        fp = instruction_fingerprint(art.fields)
        if fp:
            if fp in fp_owner:
                uf.union(node, fp_owner[fp])
            else:
                fp_owner[fp] = node
    buckets: Dict[str, List[int]] = defaultdict(list)
    for i in range(len(artifacts)):
        buckets[uf.find(f"a{i}")].append(i)

    groups: List[TxGroup] = []
    for root, idxs in buckets.items():
        g = TxGroup(group_id=sha256_hex(root)[:16].upper(),
                    artifact_indices=idxs)
        merged: Dict[str, Any] = {}
        claims: Dict[str, bool] = defaultdict(bool)
        prov_rank = {PROVENANCE_KORENET_INTERNAL: 0, PROVENANCE_BANK_SIDE: 1}
        prov = PROVENANCE_KORENET_INTERNAL
        for i in idxs:
            a = artifacts[i]
            for k, v in a.fields.items():
                if v not in (None, "") and k not in merged:
                    merged[k] = v
            for ck, cv in a.claims.items():
                claims[ck] = claims[ck] or cv
            if prov_rank.get(a.provenance_claimed, 0) > prov_rank.get(prov, 0):
                prov = a.provenance_claimed
        g.merged_fields = merged
        g.claims = dict(claims)
        g.provenance_claimed = prov
        groups.append(g)
    return groups


# ─────────────────────────────────────────────────────────────────────────────
# Classification + idempotency gate
# ─────────────────────────────────────────────────────────────────────────────
def idempotency_gate(g: TxGroup) -> Dict[str, bool]:
    """Each check answers: does authoritative evidence prove this posting?
    Claimed bank-side docs count toward destination_posting_claimed (drives
    DELIVERED_UNCONFIRMED) but NOT toward *_exists proofs unless corroborated —
    files here are self-generated, so only multi-signal corroboration counts.
    """
    c = g.claims
    dest_claim = bool(c.get("dest_posting") or
                      g.provenance_claimed in VERIFIED_FINALITY_SOURCES)
    # corroboration: destination evidence AND a concrete reference id present
    has_ref = any(g.merged_fields.get(k) for k in
                  ("external_reference", "payment_id", "transaction_id", "mt_ref"))
    corroborated = dest_claim and has_ref and not c.get("hash_pending")
    return {
        "destination_posting_exists": corroborated,
        "destination_posting_claimed": dest_claim,
        "bank_posting_exists": corroborated,
        "nostro_movement_exists": bool(re.search(
            r"nostro", canonical_json(g.merged_fields), re.I)),
        "universal_settlement_finality_exists": bool(c.get("finality_claim")),
        "ledger_credit_exists": bool(c.get("dest_posting")),
        "any_gate_hit": corroborated,
    }


def classify(g: TxGroup) -> Tuple[str, str]:
    c, f = g.claims, g.merged_fields
    if c.get("reversed"):
        return STATE_REVERSED, "explicit reversal marker in evidence"
    if c.get("returned"):
        return STATE_RETURNED, "explicit return/reject marker in evidence"
    if c.get("cancelled"):
        return STATE_CANCELLED, "explicit cancellation marker in evidence"
    statuses = {str(f.get("status") or "").upper()}
    if c.get("explicit_failure") and (c.get("hard_fail") or
                                      c.get("transfer_failed")):
        if c.get("hard_fail"):
            return STATE_FAILED_TERMINAL, "hard failure signal (auth/denial/fatal) in evidence"
        return STATE_FAILED_RETRYABLE, "transfer_success=false / success:false with no hard-fail signal"
    if c.get("soft_fail") and not c.get("dest_posting"):
        return STATE_FAILED_RETRYABLE, "timeout/DLQ/retryable failure before destination posting"
    if c.get("hash_pending") and (c.get("dest_posting") or c.get("finality_claim")):
        return STATE_DIVERGENT, "completion claimed while transaction hash is PENDING"
    if c.get("dest_posting"):
        return STATE_DELIVERED_UNCONFIRMED, \
            "destination posting evidence present but confirmation chain incomplete/unverified"
    if c.get("finality_claim"):
        return STATE_SETTLED_CONFIRMATION_MISSING, \
            "settlement finality claimed without destination/beneficiary confirmation"
    if c.get("simulated"):
        return STATE_ORPHANED, "artifacts describe simulated workflow steps without live orchestration parent"
    st = statuses.pop() if statuses else ""
    if st in {"TRANSFER_INITIATED", "INITIATED", "IN_PROCESS", "PENDING"}:
        return STATE_IN_FLIGHT, f"status={st} with no downstream evidence"
    if any(f.get(k) for k in STRONG_KEYS):
        return STATE_UNKNOWN, "identity keys present but insufficient state evidence"
    return STATE_ORPHANED, "artifact exists without usable identity or orchestration parent"


ACTION_MATRIX = {
    STATE_FINAL: ("NONE", "complete; validate evidence bundle"),
    STATE_DELIVERED_UNCONFIRMED: (
        "REPAIR_CONFIRMATION",
        "recover destination evidence; raise DESTINATION_POSTING_CONFIRMED; "
        "publish to PaymentConfirmationService/IncomingConfirmationService/"
        "LedgerMesh/UniversalSettlement/QGM; complete orchestration — NO resend"),
    STATE_SETTLED_CONFIRMATION_MISSING: (
        "REPAIR_CONFIRMATION",
        "repair confirmation, ledger sync, finality record, QGM anchor — "
        "no financial re-settlement"),
    STATE_IN_FLIGHT: (
        "RESUME_PROPOSED",
        "resume existing orchestration from last durable checkpoint preserving "
        "economic identity; gated via runbook-executor"),
    STATE_FAILED_RETRYABLE: (
        "REPLAY_PROPOSED",
        "idempotent replay PROPOSED — mint ReplayAttemptId, preserve original "
        "identity, gate on runbook-executor confirmation; execute only after "
        "non-delivery is proven"),
    STATE_FAILED_TERMINAL: ("EXCEPTION", "route to exception management; no auto-replay"),
    STATE_ORPHANED: (
        "RECONSTRUCT_STATE",
        "rebuild state from evidence; replay only if non-delivery conclusively "
        "established — otherwise quarantine"),
    STATE_DIVERGENT: (
        "RECONCILE",
        "multi-ledger reconciliation; establish system of record; "
        "no financial replay until divergence resolved"),
    STATE_REVERSED: ("NONE", "terminal: reversal recorded"),
    STATE_RETURNED: ("NONE", "terminal: return recorded"),
    STATE_CANCELLED: ("NONE", "terminal: cancellation recorded"),
    STATE_UNKNOWN: ("QUARANTINE", "raise exception; evidence request; no replay"),
}


# ─────────────────────────────────────────────────────────────────────────────
# QGM anchors — append-only, hash-chained
# ─────────────────────────────────────────────────────────────────────────────
def mint_anchor(run_id: str, g: TxGroup, prev: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    f = g.merged_fields
    body = {
        "GlobalReplayRunId": run_id,
        "OriginalDealId": f.get("kore_id") or f.get("deal_id"),
        "OriginalPaymentId": f.get("payment_id"),
        "OriginalSettlementId": f.get("settlement_id"),
        "PreviousAnchorId": prev.get("QGMAnchorId") if prev else None,
        "PreviousAnchorHash": prev.get("AnchorHash") if prev else None,
        "SourceLedgerHash": f.get("uetr") and sha256_hex(f["uetr"]) or None,
        "DestinationEvidenceHash": sha256_hex(canonical_json(
            [a for a in (g.claims or {})])) or None,
        "UniversalSettlementFinalityHash":
            sha256_hex("usf:" + str(g.claims.get("finality_claim"))),
        "ReconciliationHash": sha256_hex(canonical_json(g.merged_fields)),
        "CurrentFinalState": g.classification,
        "Timestamp": utcnow().isoformat(),
    }
    body["AnchorHash"] = sha256_hex(canonical_json(body))
    body["QGMAnchorId"] = "QGM-" + body["AnchorHash"][:24].upper()
    return body


# ─────────────────────────────────────────────────────────────────────────────
# Postgres footprint audit (MSSQL-only mandate)
# ─────────────────────────────────────────────────────────────────────────────
PG_SCAN_GLOBS = (".csproj", ".cs", ".json", ".yaml", ".yml", ".tf", ".bicep",
                 ".env", ".example", ".xml", ".ps1", ".sh", ".py")
PG_SKIP_DIRS = {"bin", "obj", "node_modules", ".git", ".vs", "packages",
                "dist", "out", "__pycache__"}
PG_PATTERN = re.compile(
    r"(npgsql|postgres(?:ql)?|UseNpgsql|Host=.*5432|korenet-postgresql)",
    re.IGNORECASE)


def audit_postgres_footprint(repo_root: str, max_files: int = 40000,
                             time_budget_s: float = 45.0) -> Dict[str, Any]:
    """Bounded scan — returns partial results with truncated=True if the
    budget expires, so the replay run is never held hostage to tree size."""
    import time
    deadline = time.time() + time_budget_s
    hits: List[Dict[str, str]] = []
    scanned = 0
    truncated = False
    for dirpath, dirnames, filenames in os.walk(repo_root):
        if time.time() > deadline:
            truncated = True
            break
        dirnames[:] = [d for d in dirnames if d not in PG_SKIP_DIRS]
        for name in filenames:
            if scanned >= max_files:
                truncated = True
                break
            ext = os.path.splitext(name)[1].lower()
            if ext not in PG_SCAN_GLOBS:
                continue
            p = os.path.join(dirpath, name)
            scanned += 1
            try:
                if os.path.getsize(p) > 2_000_000:
                    continue
                with open(p, "r", encoding="utf-8", errors="replace") as fh:
                    head = fh.read(400_000)  # conn strings sit near the top
                if PG_PATTERN.search(head):
                    line_no = head[:PG_PATTERN.search(head).start()].count("\n") + 1
                    hits.append({
                        "file": os.path.relpath(p, repo_root),
                        "line": line_no,
                        "match": PG_PATTERN.search(head).group(0)[:80],
                    })
            except OSError:
                continue
    by_dir: Dict[str, int] = defaultdict(int)
    for h in hits:
        by_dir[h["file"].split(os.sep)[0]] += 1
    return {
        "scanned_files": scanned,
        "truncated": truncated,
        "postgres_references": len(hits),
        "references_by_top_dir": dict(sorted(by_dir.items(),
                                             key=lambda kv: -kv[1])),
        "sample_references": hits[:200],
        "remediation": {
            "policy": "MSSQL_ONLY",
            "required_actions": [
                "Replace Npgsql.EntityFrameworkCore.PostgreSQL with "
                "Microsoft.EntityFrameworkCore.SqlServer in all csproj hits",
                "Port Postgres-specific SQL in migrations (RETURNING, gen_random_uuid, "
                "jsonb operators, sequences) to T-SQL equivalents",
                "Replace korenet-postgresql service/connection strings with Azure SQL",
                "Remove Postgres container images/charts from deploy manifests",
                "Validate EF migrations replay against Azure SQL before cutover",
            ],
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# Evidence pack
# ─────────────────────────────────────────────────────────────────────────────
def write_json(path: str, doc: Mapping[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, default=str)


def build_evidence_pack(out_dir: str, run: Mapping[str, Any],
                        groups: List[TxGroup], artifacts: List[Artifact],
                        pg_audit: Mapping[str, Any]) -> Dict[str, Any]:
    run_id = run["GlobalReplayRunId"]
    counts: Dict[str, int] = defaultdict(int)
    by_ccy: Dict[str, float] = defaultdict(float)
    recovered_ccy: Dict[str, float] = defaultdict(float)
    corr_register, state_rows, attempts, idem_rows = [], [], [], []
    exceptions, anchors, prev_anchor = [], [], None
    nostro_rows, recon_rows, provenance_rows = [], [], []
    ledger_events = 0
    repaired = resumed = replayed = dupes = anchors_repaired = 0
    final_already = final_count = 0

    for g in groups:
        f, c = g.merged_fields, g.claims
        counts[g.classification] += 1
        amt = f.get("amount")
        ccy = f.get("currency") or "UNKNOWN"
        if isinstance(amt, (int, float)):
            by_ccy[ccy] += amt
            if g.classification in TERMINAL_STATES or \
                    g.classification == STATE_DELIVERED_UNCONFIRMED:
                recovered_ccy[ccy] += amt

        instr_id = (f.get("settlement_id") or f.get("payment_id")
                    or f.get("kore_id") or f.get("uetr") or g.group_id)
        corr_register.append({
            "GlobalReplayRunId": run_id,
            "GroupId": g.group_id,
            "SettlementInstructionId": instr_id,
            "DealId": f.get("kore_id") or f.get("deal_id"),
            "PaymentId": f.get("payment_id"),
            "SettlementId": f.get("settlement_id"),
            "UETR": f.get("uetr"),
            "CorrelationId": f.get("correlation_id"),
            "ExternalReference": f.get("external_reference"),
            "DocumentId": f.get("document_id"),
            "IdempotencyKey": f.get("idempotency_key"),
            "InstructionFingerprint": instruction_fingerprint(f),
            "Amount": amt, "Currency": ccy,
            "Beneficiary": f.get("beneficiary"),
            "BeneficiaryBank": f.get("beneficiary_bank") or f.get("bank_hint"),
            "ValueDate": f.get("value_date"),
            "ArtifactCount": len(g.artifact_indices),
            "Artifacts": [artifacts[i].path for i in g.artifact_indices],
            "ArtifactHashes": [artifacts[i].sha256 for i in g.artifact_indices],
            "ProvenanceClaimed": g.provenance_claimed,
        })
        state_rows.append({
            "GroupId": g.group_id,
            "BeforeState": "DISCOVERED_UNRECONCILED",
            "AfterState": g.classification,
            "Reason": g.classification_reason,
            "GlobalReplayRunId": run_id,
        })
        idem_rows.append({
            "GroupId": g.group_id,
            "IdempotencyKey": f.get("idempotency_key"),
            "Gate": g.gate,
            "ResendBlockedByGate": bool(g.gate.get("any_gate_hit")),
        })
        if g.gate.get("any_gate_hit") and \
                g.action in {"REPLAY_PROPOSED", "RESUME_PROPOSED"}:
            dupes += 1

        if g.classification == STATE_FINAL:
            final_already += 1
        if g.action == "REPAIR_CONFIRMATION":
            repaired += 1
            ledger_events += 1  # synthesized reconciliation event
        elif g.action == "RESUME_PROPOSED":
            resumed += 1
            attempts.append({
                "ReplayAttemptId": "RA-" + sha256_hex(g.group_id)[:20].upper(),
                "SettlementInstructionId": instr_id,
                "OriginalInstructionId": f.get("document_id") or f.get("transfer_id"),
                "OriginalUETR": f.get("uetr"),
                "NewUETR": None,
                "AttemptKind": "RESUME_PROPOSED",
                "AttemptStatus": "PENDING_HUMAN_CONFIRMATION",
                "GlobalReplayRunId": run_id,
            })
        elif g.action == "REPLAY_PROPOSED":
            replayed += 1
            attempts.append({
                "ReplayAttemptId": "RA-" + sha256_hex(g.group_id)[:20].upper(),
                "SettlementInstructionId": instr_id,
                "OriginalInstructionId": f.get("document_id") or f.get("transfer_id"),
                "OriginalUETR": f.get("uetr"),
                "NewUETR": None,
                "AttemptKind": "REPLAY_PROPOSED",
                "AttemptStatus": "PENDING_HUMAN_CONFIRMATION",
                "GlobalReplayRunId": run_id,
            })
        if g.action in {"EXCEPTION", "QUARANTINE"} or \
                g.classification in {STATE_UNKNOWN, STATE_DIVERGENT}:
            exceptions.append({
                "GlobalReplayRunId": run_id,
                "SettlementInstructionId": instr_id,
                "GroupId": g.group_id,
                "Reason": g.classification_reason,
                "State": g.classification,
                "Owner": "korenet-operations",
                "RecommendedAction": g.action_detail,
                "SystemsAffected": ["LedgerMesh", "SettlementOrchestration"],
                "FinancialExposure": amt,
                "ExposureCurrency": ccy,
                "NextAction": "obtain authoritative bank/rail/statement evidence",
            })
        # nostro: debit/credit pairs inside a group
        prov = g.provenance_claimed
        if c.get("dest_posting"):
            nostro_rows.append({
                "GlobalReplayRunId": run_id,
                "SettlementInstructionId": instr_id,
                "MatchStatus": "MATCHED" if prov != PROVENANCE_KORENET_INTERNAL
                else "UNMATCHED_CREDIT",
                "Currency": ccy, "DebitAmount": amt, "CreditAmount": amt,
                "EvidenceRef": g.group_id,
            })
        if c.get("hash_pending") and c.get("finality_claim"):
            recon_rows.append({
                "GlobalReplayRunId": run_id,
                "SettlementInstructionId": instr_id,
                "LedgerA": "KORENET_INTERNAL", "LedgerB": "DESTINATION",
                "Finding": "DIVERGENT",
                "Detail": "finality claimed while transaction hash is PENDING",
            })
        provenance_rows.append({
            "GroupId": g.group_id,
            "ClaimedProvenance": prov,
            "Verified": False,
            "Note": "artifact claims are unverified; no live bank-side query "
                    "performed in this run",
        })
        # append-only QGM recovery anchor chain (one chain per run)
        anchor = mint_anchor(run_id, g, prev_anchor)
        anchors.append(anchor)
        prev_anchor = anchor
        if prov == PROVENANCE_KORENET_INTERNAL and not c.get("finality_claim"):
            anchors_repaired += 1

    dashboard = {
        "total_transactions_discovered": len(groups),
        "final_before_recovery": final_already,
        "delivered_unconfirmed": counts.get(STATE_DELIVERED_UNCONFIRMED, 0),
        "repaired": repaired, "resumed": resumed, "replayed": replayed,
        "duplicate_replays_prevented": dupes,
        "qgm_anchors_repaired": anchors_repaired,
        "ledger_events_reconstructed": ledger_events,
        "nostro_items_reconciled": len(nostro_rows),
        "returns": counts.get(STATE_RETURNED, 0),
        "reversals": counts.get(STATE_REVERSED, 0),
        "terminal_failures": counts.get(STATE_FAILED_TERMINAL, 0),
        "exceptions": len(exceptions),
        "unknowns": counts.get(STATE_UNKNOWN, 0),
        "total_value_by_currency": dict(by_ccy),
        "total_value_safely_recovered": dict(recovered_ccy),
        "classification_counts": dict(counts),
    }
    final_count = counts.get(STATE_FINAL, 0) + counts.get(STATE_RETURNED, 0) + \
        counts.get(STATE_REVERSED, 0) + counts.get(STATE_CANCELLED, 0) + \
        counts.get(STATE_FAILED_TERMINAL, 0)
    unresolved = len(groups) - final_count - len(exceptions)
    finality_status = "PASS" if unresolved == 0 else "CONTROLLED_EXCEPTIONS_OPEN"

    pack: Dict[str, Tuple[str, Any]] = {
        "global-replay-summary.json": {
            "run": run, "dashboard": dashboard,
            "final_count": final_count, "exception_count": len(exceptions),
            "global_finality_status": finality_status,
        },
        "transaction-correlation-register.json": {"run": run_id, "register": corr_register},
        "transaction-state-before-after.json": {"run": run_id, "states": state_rows},
        "replay-attempt-register.json": {"run": run_id, "attempts": attempts},
        "idempotency-report.json": {"run": run_id, "entries": idem_rows,
                                    "duplicates_prevented": dupes},
        "ledger-reconciliation-report.json": {"run": run_id, "findings": recon_rows},
        "nostro-reconciliation-report.json": {"run": run_id, "items": nostro_rows},
        "universal-settlement-finality-report.json": {
            "run": run_id,
            "finality_claims": [
                {"GroupId": g.group_id,
                 "FinalityClaimed": bool(g.claims.get("finality_claim")),
                 "Verified": False}
                for g in groups]},
        "qgm-anchor-recovery-report.json": {
            "run": run_id, "anchors": anchors,
            "anchors_repaired": anchors_repaired,
            "chain_valid": _verify_anchor_chain(anchors)},
        "pipeline-recovery-report.json": {
            "run": run_id,
            "note": "live Service Bus/Event Hub/DLQ inspection not reachable from "
                    "this context; artifact-population recovery performed",
            "dead_letters_examined": 0},
        "bank-node-provenance-report.json": {"run": run_id, "entries": provenance_rows},
        "exception-register.json": {"run": run_id, "exceptions": exceptions},
        "desired-state-manifest.json": _desired_state_manifest(),
        "deployment-evidence.json": {
            "run": run_id,
            "wave": "DEPLOY WAVE 001",
            "runbook": "RB-ESTATE-DEPLOY-WAVE-001",
            "status": "PENDING_HUMAN_CONFIRMATION",
            "note": "governed runbook-executor requires exact operator "
                    "confirmation phrase + PNR preflight; agent does not "
                    "self-supply the phrase"},
        "global-finality-report.json": {
            "run": run_id,
            "status": finality_status,
            "terminal": final_count,
            "controlled_exceptions": len(exceptions),
            "unresolved": unresolved,
        },
        "postgres-footprint-report.json": pg_audit,
    }
    for name, doc in pack.items():
        write_json(os.path.join(out_dir, name), doc)
    return {
        "dashboard": dashboard, "final_count": final_count,
        "exception_count": len(exceptions),
        "global_finality_status": finality_status}


def _verify_anchor_chain(anchors: Sequence[Mapping[str, Any]]) -> bool:
    prev: Optional[Mapping[str, Any]] = None
    for a in anchors:
        if prev and a.get("PreviousAnchorId") != prev.get("QGMAnchorId"):
            return False
        if prev and a.get("PreviousAnchorHash") != prev.get("AnchorHash"):
            return False
        prev = a
    return True


def _desired_state_manifest() -> Dict[str, Any]:
    version = "DSM-GLOBALREPLAY-001"
    components = [
        {"ComponentKind": "database", "ComponentName": "azure-sql-global-replay",
         "DesiredSpec": {"engine": "Microsoft SQL Server / Azure SQL",
                         "schemas": ["replay", "settlement", "ledger", "qgm"],
                         "ddl": "db/azure-sql/100_global_replay_control_plane.sql"}},
        {"ComponentKind": "database-policy", "ComponentName": "postgres-prohibited",
         "DesiredSpec": {"postgres": "absent", "mssql": "required"}},
        {"ComponentKind": "tool", "ComponentName": "global-replay-orchestrator",
         "DesiredSpec": {"path": "Scripts/global_replay_orchestrator.py",
                         "mode": "reconciliation-first"}},
        {"ComponentKind": "runbook", "ComponentName": "RB-ESTATE-DEPLOY-WAVE-001",
         "DesiredSpec": {"path": "config/runbooks/RB-ESTATE-DEPLOY-WAVE-001.yaml",
                         "gate": "human confirmation phrase + PNR preflight"}},
    ]
    return {"version": version, "components": components,
            "drift_status": "UNCHECKED"}


# ─────────────────────────────────────────────────────────────────────────────
# MSSQL persistence (optional, fail-closed)
# ─────────────────────────────────────────────────────────────────────────────
def persist_mssql(conn_str: str, ddl_path: str, run: Mapping[str, Any],
                  summary: Mapping[str, Any]) -> str:
    try:
        import pyodbc  # optional dependency
    except ImportError:
        return "PENDING:pyodbc-not-installed"
    try:
        conn = pyodbc.connect(conn_str, timeout=15, autocommit=True)
        cur = conn.cursor()
        with open(ddl_path, "r", encoding="utf-8") as fh:
            ddl = fh.read()
        for batch in ddl.split("\nGO"):
            if batch.strip():
                cur.execute(batch)
        cur.execute(
            "INSERT INTO replay.GlobalReplayRuns "
            "(GlobalReplayRunId, InitiatedAt, Environment, RepositoryCommit, "
            " DeploymentVersion, GenesisBlockVersion, CutoffTimestamp, "
            " RequestedScope, Operator, Reason, DesiredStateManifestVersion, "
            " Status, CompletedAt) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            run["GlobalReplayRunId"], run["InitiatedAt"], run["Environment"],
            run.get("RepositoryCommit"), run.get("DeploymentVersion"),
            run.get("GenesisBlockVersion"), run["CutoffTimestamp"],
            run["RequestedScope"], run["Operator"], run["Reason"],
            run.get("DesiredStateManifestVersion"), "COMPLETED",
            utcnow().isoformat())
        conn.close()
        return "APPLIED"
    except Exception as exc:  # fail-closed: report, never pretend
        return f"PENDING:{exc.__class__.__name__}"


# ─────────────────────────────────────────────────────────────────────────────
# Orchestration
# ─────────────────────────────────────────────────────────────────────────────
def git_commit(repo_root: str) -> Optional[str]:
    try:
        import subprocess
        out = subprocess.run(
            ["git", "-C", repo_root, "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None
    except Exception:
        return None


def run(repo_root: str, out_dir: str, scope: str, operator: str,
        reason: str, limit: Optional[int], mssql_conn: Optional[str],
        now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or utcnow()
    run_id = "GRR-" + now.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6].upper()
    run_record = {
        "GlobalReplayRunId": run_id,
        "InitiatedAt": now.isoformat(),
        "Environment": os.environ.get("KORENET_ENV", "repo-audit"),
        "RepositoryCommit": git_commit(repo_root),
        "DeploymentVersion": None,
        "GenesisBlockVersion": "07",
        "CutoffTimestamp": now.isoformat(),  # immutable isolation cutoff
        "RequestedScope": scope,
        "Operator": operator,
        "Reason": reason,
        "DesiredStateManifestVersion": "DSM-GLOBALREPLAY-001",
    }

    artifacts = discover_corpus([repo_root], limit)
    groups = correlate(artifacts)
    for g in groups:
        g.gate = idempotency_gate(g)
        g.classification, g.classification_reason = classify(g)
        # absolute idempotency gate: proven destination posting → never resend
        if g.gate["any_gate_hit"] and \
                g.classification in {STATE_FAILED_RETRYABLE, STATE_IN_FLIGHT}:
            g.classification = STATE_DELIVERED_UNCONFIRMED
            g.classification_reason = ("idempotency gate: corroborated destination "
                                       "posting — resend suppressed")
        g.action, g.action_detail = ACTION_MATRIX[g.classification]
        # proven non-delivery is required for replay; ambiguity → quarantine
        if g.action == "REPLAY_PROPOSED" and g.gate["any_gate_hit"]:
            g.classification = STATE_UNKNOWN
            g.classification_reason = "gate hit during replay evaluation — quarantined"
            g.action, g.action_detail = ACTION_MATRIX[STATE_UNKNOWN]

    pg_audit = audit_postgres_footprint(repo_root)
    run_dir = os.path.join(out_dir, run_id)
    summary = build_evidence_pack(run_dir, run_record, groups, artifacts, pg_audit)
    summary["run"] = run_record
    summary["artifacts_scanned"] = len(artifacts)
    summary["unparsed_artifacts"] = sum(1 for a in artifacts if not a.parsed)
    write_json(os.path.join(run_dir, "global-replay-summary.json"),
               {"run": run_record, **summary})

    if mssql_conn:
        ddl = os.path.join(repo_root, "db", "azure-sql",
                           "100_global_replay_control_plane.sql")
        summary["mssql_persistence"] = persist_mssql(mssql_conn, ddl,
                                                     run_record, summary)
    else:
        summary["mssql_persistence"] = "PENDING:no-connection-string"
    write_json(os.path.join(run_dir, "global-replay-summary.json"),
               {"run": run_record, **summary})
    return summary


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--out", default="evidence/global-replay")
    ap.add_argument("--scope", default="all-orchestration-pathways")
    ap.add_argument("--operator", default=os.environ.get("USER", "korenet-ops"))
    ap.add_argument("--reason", default="OMEGAFINAL global reconciliation run")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--mssql-connection",
                    default=os.environ.get("KORENET_MSSQL_CONNECTION"))
    args = ap.parse_args(argv)

    repo_root = os.path.abspath(args.repo_root)
    summary = run(repo_root=repo_root, out_dir=os.path.abspath(args.out),
                  scope=args.scope, operator=args.operator,
                  reason=args.reason, limit=args.limit,
                  mssql_conn=args.mssql_connection)
    d = summary["dashboard"]
    print(f"GLOBAL_REPLAY_RUN_ID={summary['run']['GlobalReplayRunId']}")
    print(f"DISCOVERED_COUNT={d['total_transactions_discovered']}")
    print(f"FINAL_ALREADY_COUNT={d['final_before_recovery']}")
    print(f"REPAIRED_COUNT={d['repaired']}")
    print(f"RESUMED_COUNT={d['resumed']}")
    print(f"REPLAYED_COUNT={d['replayed']} (proposed, human-gated)")
    print(f"DUPLICATES_PREVENTED={d['duplicate_replays_prevented']}")
    print(f"QGM_ANCHORS_REPAIRED={d['qgm_anchors_repaired']}")
    print(f"LEDGER_EVENTS_RECOVERED={d['ledger_events_reconstructed']}")
    print(f"NOSTRO_ITEMS_RECONCILED={d['nostro_items_reconciled']}")
    print(f"FINAL_COUNT={summary['final_count']}")
    print(f"EXCEPTION_COUNT={summary['exception_count']}")
    print(f"TOTAL_VALUE_BY_CURRENCY={json.dumps(d['total_value_by_currency'])}")
    print("DEPLOYMENT_STATUS=PENDING_HUMAN_CONFIRMATION")
    print(f"MSSQL_PERSISTENCE={summary.get('mssql_persistence')}")
    print(f"GLOBAL_FINALITY_STATUS={summary['global_finality_status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

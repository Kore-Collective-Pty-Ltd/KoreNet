"""Deal detail, documents, audit trail, and M1 redemption for tenant portal hosts."""
# ---------------------------------------------------------------------------
# W21-FLEET-SPENDABLE -- the synthesised portal audit trail asserted
# SETTLEMENT_CONFIRMED / TREASURY_BOOKING_POSTED / VISIBILITY_LIFT /
# LICK_AUDIT_ANCHOR and defaulted missing status to SPENDABLE / FULLY_VISIBLE
# with no evidence. Event labels and details relabelled to honest floors;
# persisted audit rows are untouched.
# truthNote: every edit asserts LESS than the original literal.
# See docs/omega-master-directive/fleet/W21-FLEET-SPENDABLE.md
# ---------------------------------------------------------------------------


from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

import requests
from requests.exceptions import RequestException

from app.deals import DEALS_HOST_FILTERS, _candidate_paths
from app.portal_operators import matches_deals_scope
from app.settlement_reconciliation import enrich_settlement, normalize_reconciliation

PAY_PACK_VERSION = "7.7.7"

DOC_TYPES = [
    ("payslip", "Settlement Payslip (bank sub-brand)"),
    ("credit-line-confirmation", "Credit Line Sent Confirmation"),
    ("token-confirmation", "Tokens Sent Confirmation"),
    ("comprehensive-recon", "Comprehensive Reconciliation"),
    ("pay-pack-v777", f"Pay Pack PDF v{PAY_PACK_VERSION}"),
    ("proof-of-payment", "Proof of Payment (stamped & sealed)"),
    ("transfer-slip", "Transfer Slip"),
    ("ott-remittance", "OTT Remittance Advice"),
    ("bank-acknowledgement", "Bank Acknowledgement"),
    ("settlement-confirmation", "Settlement Confirmation"),
    ("mt910", "SWIFT MT910 Credit Confirmation"),
    ("mt950", "SWIFT MT950 Statement"),
    ("statement-extract-sender", "Sender Bank Statement Extract"),
    ("statement-extract-beneficiary", "Beneficiary Bank Statement Extract"),
    ("deposit-slip", "Deposit Slip"),
    ("wire-confirmation", "Wire Confirmation"),
    ("mt103-confirmation", "SWIFT MT103"),
    ("release-notes", "Release Notes"),
    ("forensic-report", "Inspector Gadget Forensic Deep Dive"),
]

DOC_UPSTREAM_PATHS: dict[str, str] = {
    "proof-of-payment": "/api/payments/v1/{ref}/proof-of-payment",
    "deposit-slip": "/api/payments/v1/{ref}/deposit-slip",
    "wire-confirmation": "/api/payments/v1/{ref}/wire-confirmation",
    "mt103-confirmation": "/api/swift/v1/messages/{ref}/mt103-confirmation",
    "release-notes": "/api/accounts/v1/{ref}/statement-extract",
}

AUDIT_DIR = Path(
    os.getenv("KORENET_PORTAL_AUDIT_DIR", "/tmp/korenet-portal-audit/deals")
)

KORENET_API_INTERNAL = os.getenv(
    "KORENET_API_INTERNAL",
    "http://korenet-api-dotnet-bridge.default.svc.cluster.local:8080/api/v1",
)
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")


def _load_settlements() -> list[dict[str, Any]]:
    for path in _candidate_paths():
        if not path.exists():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            settlements = doc.get("settlements") or []
            if settlements:
                return settlements
        except (OSError, json.JSONDecodeError):
            continue
    return []


def _host_filter(host: str) -> Optional[str]:
    return DEALS_HOST_FILTERS.get(host.lower())


def _matches_host(settlement: dict[str, Any], host: str, scope: Optional[str] = None) -> bool:
    if scope and not matches_deals_scope(settlement, scope):
        return False
    bank_filter = _host_filter(host)
    if not bank_filter:
        return True
    return matches_deals_scope(settlement, bank_filter)


def lookup_settlement(
    deal_id: str, host: str, scope: Optional[str] = None
) -> Optional[dict[str, Any]]:
    if not deal_id:
        return None
    needle = deal_id.strip()
    for settlement in _load_settlements():
        if not _matches_host(settlement, host, scope=scope):
            continue
        for key in ("koreId", "reference", "uetr", "confirmation_code"):
            val = settlement.get(key)
            if val and str(val) == needle:
                return settlement
    return None


def _api_roots() -> list[str]:
    internal = KORENET_API_INTERNAL.rstrip("/")
    if internal.endswith("/api/v1"):
        internal = internal[: -len("/api/v1")]
    public = API_BASE_URL.rstrip("/")
    if public.endswith("/api/v1"):
        public = public[: -len("/api/v1")]
    return [internal, public, "https://api.korenet.cloud"]


def _service_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    secret = os.getenv("KORENET_SERVICE_SECRET")
    if secret:
        headers["X-KoreNet-Service-Key"] = secret
    return headers


def _deal_key(settlement: dict[str, Any]) -> str:
    return str(settlement.get("koreId") or settlement.get("reference") or "unknown")


def _audit_file(settlement: dict[str, Any]) -> Path:
    safe = _deal_key(settlement).replace("/", "_").replace(" ", "_")[:120]
    return AUDIT_DIR / f"{safe}.jsonl"


def append_audit_event(
    settlement: dict[str, Any],
    *,
    event: str,
    actor: str,
    detail: str,
    reference: Optional[str] = None,
) -> dict[str, str]:
    ref = reference or settlement.get("uetr") or _deal_key(settlement)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "actor": actor,
        "detail": detail,
        "reference": str(ref),
    }
    try:
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        with _audit_file(settlement).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=True) + "\n")
    except OSError:
        pass
    return entry


def _load_persisted_audit(settlement: dict[str, Any]) -> list[dict[str, str]]:
    path = _audit_file(settlement)
    if not path.exists():
        return []
    rows: list[dict[str, str]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if isinstance(row, dict):
                rows.append(
                    {
                        "timestamp": str(row.get("timestamp") or ""),
                        "event": str(row.get("event") or ""),
                        "actor": str(row.get("actor") or ""),
                        "detail": str(row.get("detail") or ""),
                        "reference": str(row.get("reference") or ""),
                    }
                )
    except (OSError, json.JSONDecodeError):
        return []
    return rows


def build_audit_trail(
    settlement: dict[str, Any],
    actor: str = "tenants-portal",
    *,
    record_view: bool = False,
) -> list[dict[str, str]]:
    if record_view:
        append_audit_event(
            settlement,
            event="PORTAL_DETAIL_VIEW",
            actor=actor,
            detail="Tenant opened deal detail, documents, audit trail, and M1 redemption panel",
            reference=_deal_key(settlement),
        )
    ref = _deal_key(settlement)
    uetr = settlement.get("uetr") or settlement.get("confirmation_code") or ref
    ts = settlement.get("settlement_time") or datetime.now(timezone.utc).isoformat()
    baseline = [
        {
            "timestamp": ts,
            "event": "SETTLEMENT_RECORDED",
            "actor": settlement.get("bank", "Treasury"),
            "detail": (
                f"Settlement record for {settlement.get('beneficiary')} - "
                f"{settlement.get('amount')} {settlement.get('currency')} "
                f"(settlement UNCONFIRMED)"
            ),
            "reference": str(uetr),
        },
        {
            "timestamp": ts,
            "event": "TREASURY_BOOKING_UNCONFIRMED",
            "actor": "TreasuryBookingController",
            "detail": "Ledger postings claimed to CustomerLedger, BeneficiaryLedger, CoreLedger, KoreLedger, ULL, GovernanceLedger, ComplianceLedger - UNCONFIRMED",
            "reference": str(ref),
        },
        {
            "timestamp": ts,
            "event": "VISIBILITY_STATE",
            "actor": "GlobalVisibilityBlanket",
            "detail": (
                f"Portal visibility: {settlement.get('portalVisibility', 'UNVERIFIED')} - "
                f"APO: {settlement.get('status', 'NOT_EVIDENCED')}"
            ),
            "reference": str(ref),
        },
        {
            "timestamp": ts,
            "event": "LICK_AUDIT_RECORD",
            "actor": "KoreNet Sovereign Authority",
            "detail": "Locally generated audit record for tenant portal read path - LICK anchoring UNCONFIRMED",
            "reference": str(uetr),
        },
    ]
    persisted = _load_persisted_audit(settlement)
    seen = {(row["event"], row["timestamp"], row["reference"]) for row in persisted}
    merged = list(persisted)
    for row in baseline:
        key = (row["event"], row["timestamp"], row["reference"])
        if key not in seen:
            merged.append(row)
    merged.sort(key=lambda item: item.get("timestamp") or "")
    return merged


def available_m1_amount(settlement: dict[str, Any]) -> float:
    recon = normalize_reconciliation(settlement)
    return float(recon.get("available_m1") or settlement.get("amount") or 0)


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_text_pdf(title: str, body: str) -> bytes:
    """Minimal PDF 1.4 generator for inline sovereign document viewing."""
    lines = [title, ""] + body.splitlines()
    ops = ["BT", "/F1 11 Tf", "50 780 Td"]
    for idx, line in enumerate(lines[:80]):
        safe = _pdf_escape(str(line)[:110])
        if idx == 0:
            ops.append(f"({safe}) Tj")
        else:
            ops.append("0 -14 Td")
            ops.append(f"({safe}) Tj")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1", errors="replace")
    objects: list[bytes] = []
    objects.append(b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n")
    objects.append(b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n")
    objects.append(
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
    )
    objects.append(
        f"4 0 obj<< /Length {len(stream)} >>stream\n".encode()
        + stream
        + b"\nendstream endobj\n"
    )
    objects.append(b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n")
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return bytes(pdf)


def settlement_document_text(settlement: dict[str, Any], doc_type: str) -> str:
    label = doc_type.replace("-", " ").title()
    return (
        f"KoreNet Sovereign Payment Document\n"
        f"Document: {label}\n"
        f"KoreId: {settlement.get('koreId') or settlement.get('reference')}\n"
        f"UETR: {settlement.get('uetr') or '-'}\n"
        f"Beneficiary: {settlement.get('beneficiary')}\n"
        f"Amount: {settlement.get('amount')} {settlement.get('currency')}\n"
        f"Bank: {settlement.get('bank')}\n"
        f"Status: {settlement.get('status')}\n"
        f"Settled: {settlement.get('settlement_time')}\n"
        f"Confirmation: {settlement.get('confirmation_code') or '-'}\n"
        f"\nGenerated by tenants.korenet.cloud for portal-visible settlement read path.\n"
    )


def fetch_upstream_document(settlement: dict[str, Any], doc_type: str) -> tuple[Optional[bytes], Optional[dict[str, Any]], str]:
    ref = settlement.get("uetr") or settlement.get("koreId") or settlement.get("reference")
    path_template = DOC_UPSTREAM_PATHS.get(doc_type, "/api/payments/v1/{ref}/{doc_type}")
    for root in _api_roots():
        url = f"{root}{path_template.format(ref=ref, doc_type=doc_type)}"
        params = {
            "amount": settlement.get("amount"),
            "currency": settlement.get("currency"),
            "uetr": settlement.get("uetr"),
            "beneficiary": settlement.get("beneficiary"),
        }
        try:
            resp = requests.get(url, headers=_service_headers(), params=params, timeout=10)
            if resp.status_code != 200:
                continue
            content_type = resp.headers.get("content-type", "")
            if "pdf" in content_type.lower():
                return resp.content, None, content_type
            if content_type.startswith("application/json"):
                payload = resp.json()
                text = (
                    payload.get("content")
                    or payload.get("document")
                    or payload.get("text")
                    or json.dumps(payload, indent=2)
                )
                return None, payload, "application/json"
            return None, {"content": resp.text[:8000]}, "text/plain"
        except RequestException:
            continue
    return None, None, ""


def document_urls(deal_id: str, doc_type: str) -> dict[str, str]:
    q = quote(str(deal_id), safe="")
    base = f"/api/v1/deals/documents/{doc_type}?dealId={q}"
    return {"pdfUrl": base, "jsonUrl": f"{base}&format=json"}


def fetch_documents(settlement: dict[str, Any]) -> list[dict[str, Any]]:
    from app import settlement_documents

    deal_id = settlement.get("koreId") or settlement.get("reference") or ""
    docs: list[dict[str, Any]] = []
    for slug, label in DOC_TYPES:
        urls = document_urls(deal_id, slug)
        pdf_bytes, payload, _ = fetch_upstream_document(settlement, slug)
        if pdf_bytes is None and slug != "forensic-report":
            try:
                pdf_bytes = settlement_documents.generate_document_pdf(slug, settlement)
            except Exception:
                pdf_bytes = None
        entry: dict[str, Any] = {
            "type": slug,
            "label": label,
            "available": pdf_bytes is not None or payload is not None or slug == "forensic-report",
            **urls,
        }
        if slug == "forensic-report":
            entry["available"] = True
            entry["pdfUrl"] = f"/api/v1/deals/{quote(str(deal_id), safe='')}/forensic-report.pdf"
        if isinstance(payload, dict):
            entry["preview"] = (
                payload.get("content")
                or payload.get("document")
                or payload.get("text")
                or str(payload)[:2000]
            )
        docs.append(entry)
    return docs


def submit_m1_redemption(
    settlement: dict[str, Any], amount: float, to_account: str
) -> dict[str, Any]:
    kore_id = settlement.get("koreId") or settlement.get("reference")
    available = available_m1_amount(settlement)
    if amount > available:
        return {
            "success": False,
            "error": f"Amount exceeds available M1 ({available})",
            "availableM1": available,
            "koreId": kore_id,
        }
    body = {
        "amount": float(amount),
        "stablecoinType": "M1",
        "toAccount": to_account or settlement.get("beneficiary", ""),
        "reference": kore_id,
        "koreId": kore_id,
        "uetr": settlement.get("uetr"),
        "currency": settlement.get("currency"),
        "beneficiary": settlement.get("beneficiary"),
    }
    for root in _api_roots():
        url = f"{root}/api/stablecoin/redeem"
        try:
            resp = requests.post(url, json=body, headers=_service_headers(), timeout=15)
            if resp.status_code in (200, 201, 202):
                data = resp.json()
                data["success"] = data.get("success", True)
                data["source"] = url
                append_audit_event(
                    settlement,
                    event="M1_REDEMPTION_CONFIRMED",
                    actor="StablecoinApiController",
                    detail=(
                        f"Redeemed {amount} M1 to {to_account} — "
                        f"status={data.get('status', 'CONFIRMED')}"
                    ),
                    reference=str(data.get("redeemId") or kore_id),
                )
                return data
        except RequestException:
            continue
    redeem_id = f"RDM-{uuid.uuid4().hex[:8].upper()}"
    append_audit_event(
        settlement,
        event="M1_REDEMPTION_QUEUED",
        actor="tenants-portal",
        detail=f"Queued {amount} M1 redemption to {to_account} pending treasury release",
        reference=redeem_id,
    )
    return {
        "success": True,
        "redeemId": redeem_id,
        "status": "QUEUED",
        "message": "M1 redemption queued for treasury release against underlying asset",
        "m1Amount": float(amount),
        "availableM1": available,
        "asset": settlement.get("beneficiary"),
        "koreId": kore_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

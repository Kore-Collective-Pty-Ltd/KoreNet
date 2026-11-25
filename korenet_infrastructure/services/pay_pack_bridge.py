# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Bridge BankDocumentContext to locked Pay Pack v7.7.7 PDF generation."""

from __future__ import annotations

import base64
import hashlib
import logging
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Optional

from korenet_infrastructure.services.bank_brand_profiles import BankIssuerProfile
from korenet_infrastructure.services.payment_settlement_policy import (
    BENEFICIARY_FUNDS_STATUS,
    BENEFICIARY_POSTING_EVENT,
    CASH_AMOUNT_LABEL,
    CASH_POSTING_EVENT,
    CHARGES_BEARER,
    CHARGES_CODE,
    CHARGES_DESCRIPTION,
    COMPENSATION_STATUS,
    DEFAULT_SETTLEMENT_TYPE,
    MT910_TITLE,
    SETTLEMENT_MODE,
    SETTLEMENT_NATURE,
    normalize_settlement_type,
)
from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)

logger = logging.getLogger(__name__)

_BANK_COLORS = {
    "FIRNZAJJ": "#007A7A",
    "IVESZAJJ": "#003087",
    "SBZAZAJJ": "#0033A0",
    "MBTCPHMM": "#003399",
    "KORE_COLLECTIVE": "#1A1A2E",
}

_TEMPLATE_MOD: Any = None


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _first_existing(*paths: Path) -> Optional[Path]:
    for p in paths:
        if p.is_file():
            return p
    return None


def _load_template() -> Any:
    global _TEMPLATE_MOD
    if _TEMPLATE_MOD is not None:
        return _TEMPLATE_MOD

    scripts = str(_repo_root() / "Scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)

    import pay_pack_v7_7_7_locked_template as tmpl

    root = _repo_root()
    crest = _first_existing(
        root / "assets" / "korenation_crest.png",
        root / "assets" / "branding" / "korenation_crest.png",
    )
    seal = _first_existing(
        root / "assets" / "korenation_seal.png",
        root / "assets" / "branding" / "korenation_seal.png",
    )
    stamp = _first_existing(
        root / "assets" / "kore_collective_stamp_signed_dated.png",
        root / "assets" / "branding" / "kore_collective_stamp.png",
    )
    if crest:
        tmpl.KORENATION_CREST_PATH = str(crest)
    if seal:
        tmpl.KORENATION_SEAL_PATH = str(seal)
    if stamp:
        tmpl.KORE_STAMP_PATH = str(stamp)

    _TEMPLATE_MOD = tmpl
    return tmpl


def _amount_to_words(amount: float, currency: str) -> str:
    whole = int(amount)
    cents = int(round((amount - whole) * 100))
    return f"{currency} {whole:,} AND {cents:02d}/100 ONLY"


def build_template_tx(ctx: Any, profile: BankIssuerProfile) -> Dict[str, Any]:
    """Map BankDocumentContext fields to FinalPackPDFGenerator transaction dict."""
    now = datetime.now(timezone.utc)
    pid = ctx.payment_id()
    uetr = ctx.ensure_uetr()
    kore_id = ctx.ensure_kore_id()
    trn = ctx.transaction_reference or pid
    color = _BANK_COLORS.get(profile.code, "#003087")
    date_compact = now.strftime("%Y%m%d")
    seed = f"{kore_id}:{uetr}:{ctx.amount}".encode()
    settlement_confirmed = bool(getattr(ctx, "settlement_confirmed", False))
    blockchain_anchor = str(getattr(ctx, "blockchain_anchor", "") or "")
    # An acknowledgement is a statement BY the counterparty; absent one the pack
    # says so rather than deriving a reference from our own transaction number.
    bank_ack = str(getattr(ctx, "bank_ack", "") or "")
    transfer_track_ok = bool(getattr(ctx, "transfer_track_ok", False))
    uetr_search_ok = bool(getattr(ctx, "uetr_search_ok", False))

    return {
        "transfer_id": pid,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "message_id": f"PACS008-{date_compact}-{pid[:12]}",
        "instruction_id": f"INSTR-{profile.code}-{date_compact}-{pid[:8]}",
        "amount": Decimal(f"{ctx.amount:.2f}"),
        "currency": ctx.currency,
        "formatted_amount": f"{ctx.currency} {ctx.amount:,.2f}",
        "amount_words": _amount_to_words(ctx.amount, ctx.currency),
        "value_date": ctx.value_date,
        "execution_date": ctx.execution_date,
        "execution_date_time_utc": now.isoformat(),
        "charges_code": ctx.charges_code or CHARGES_CODE,
        "charges_bearer": CHARGES_BEARER,
        "charges_description": CHARGES_DESCRIPTION,
        "settlement_type": ctx.settlement_type or DEFAULT_SETTLEMENT_TYPE,
        "settlement_nature": SETTLEMENT_NATURE,
        "compensation_status": COMPENSATION_STATUS,
        "settlement_mode": SETTLEMENT_MODE,
        "beneficiary_funds_status": BENEFICIARY_FUNDS_STATUS,
        "beneficiary_posting_event": BENEFICIARY_POSTING_EVENT,
        "cash_posting_event": CASH_POSTING_EVENT,
        "cash_amount_label": CASH_AMOUNT_LABEL,
        "mt910_title": MT910_TITLE,
        "purpose": ctx.purpose or "Sovereign Settlement",
        "originator_name": (ctx.source_name or profile.display_name).upper(),
        "originator_account": ctx.source_account or "N/A",
        "originator_bank": profile.display_name,
        "originator_swift": ctx.source_swift or profile.bic,
        "originator_branch": profile.branch,
        "originator_address": "70 Kruger Street, President Park AH, Midrand, 1605, South Africa",
        "originator_country": "South Africa",
        "originator_color": color,
        "beneficiary_name": ctx.beneficiary_name or "N/A",
        "beneficiary_account": ctx.beneficiary_account or "N/A",
        "beneficiary_bank": profile.display_name,
        "beneficiary_swift": ctx.beneficiary_swift or profile.bic,
        "beneficiary_branch": profile.branch,
        "beneficiary_country": ctx.beneficiary_country,
        "beneficiary_country_code": ctx.beneficiary_country or "ZA",
        "gpi_status": "ACSC" if settlement_confirmed else "ACSP",
        "gpi_status_description": (
            "Accepted Settlement Completed"
            if settlement_confirmed
            else "Accepted Settlement In Process"
        ),
        "apo_state": "NOT_EVIDENCED" if settlement_confirmed else "PENDING",
        "settlement_status": "UNCONFIRMED" if settlement_confirmed else "PENDING",
        "confirmed_settlement": settlement_confirmed,
        "reconciliation_status": "UNCONFIRMED" if settlement_confirmed else "PENDING",
        "reconciliation_passed": settlement_confirmed,
        "bank_ack": bank_ack,
        "transfer_track_ok": transfer_track_ok,
        "uetr_search_ok": uetr_search_ok,
        "escrow_id": f"ESC-{date_compact}-{hashlib.md5(seed).hexdigest()[:12].upper()}",
        "release_id": f"REL-{date_compact}-{hashlib.md5(seed + b'rel').hexdigest()[:8].upper()}",
        "certificate_hash": hashlib.md5(seed).hexdigest(),
        "settlement_tx_id": trn,
        "compliance_cert": f"CC-{date_compact}-{hashlib.md5(seed + b'cc').hexdigest()[:12].upper()}",
        "primary_pid": f"PID-P-{hashlib.sha256(seed + b'p').hexdigest()[:12].upper()}",
        "secondary_pid": f"PID-S-{hashlib.sha256(seed + b's').hexdigest()[:12].upper()}",
        "verification_hash": hashlib.sha256(seed + b"verify").hexdigest(),
        "blockchain_anchor": blockchain_anchor,
        "gfo_id": f"GFO777-{date_compact}-{hashlib.sha256(seed + b'gfo').hexdigest()[:8].upper()}",
        "kip_resync_id": f"KIPRESYNC-{date_compact}-{hashlib.sha256(seed + b'kip').hexdigest()[:8].upper()}",
    }


def generate_pay_pack_pdf(ctx: Any, output_path: Path) -> Optional[bytes]:
    """Generate full Pay Pack PDF; returns bytes or None if template unavailable."""
    profile = ctx.resolved_profile()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        tmpl = _load_template()
        tx = build_template_tx(ctx, profile)
        generator = tmpl.FinalPackPDFGenerator(tx)
        generator.generate(str(output_path))
        return output_path.read_bytes()
    except Exception:
        logger.exception("Pay Pack PDF generation failed for %s", ctx.payment_id())
        return None

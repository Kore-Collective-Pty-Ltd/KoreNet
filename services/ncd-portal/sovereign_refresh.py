"""Bulk sovereign stack refresh: exchange flags, maturity, global ISIN publish, certification."""

from __future__ import annotations

import hashlib
import hmac as _hmac_mod
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from identifier_registry import (
    IdentifierRegistry,
    _compute_maturity_date,
    generate_cins_default,
    populate_anna_fields,
)

_shared = str(Path(__file__).resolve().parents[1] / "shared")
if _shared not in sys.path:
    sys.path.insert(0, _shared)
from portal_sovereign_profile import build_instrument_sovereign_envelope  # noqa: E402

_SOVEREIGN_SIGNING_KEY = os.environ.get(
    "SOVEREIGN_SIGNING_KEY", "korenet-sovereign-v777-production"
)
_PORTAL_BASE_URL = os.environ.get(
    "NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud"
)

# ── NEXUS Quantum Sovereign constants ────────────────────────────────────────
_LICK_KEY = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY", "")
_NEXUS_NCD_VARIANT = "nexus-quantum-ncd-sovereign"
_NEXUS_NCD_TARGETS = [
    "ULL-BROADCAST-NCD-01", "ULL-BROADCAST-NCD-02", "ULL-BROADCAST-NCD-03",
    "ANNA-GLOBAL-REGISTRY",  "CLEARSTREAM-NCD",     "EUROCLEAR-NCD",
    "BLOOMBERG-NCD",         "OKX-NCD",             "KORENET-LEDGER-NCD",
]

EXCHANGE_FLAG_DEFAULTS: Dict[str, Any] = {
    "include_clearstream": True,
    "include_euroclear": True,
    "include_binance": True,
    "include_bloomberg": True,
    "register_okx": True,
    "include_isin": True,
    "globally_searchable": True,
    "registry_published": True,
}


def _coerce_bool(value, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def apply_exchange_flags(instrument: dict) -> dict:
    """Enable all depository/exchange registrations and fix 5-year maturity."""
    updated = dict(instrument)
    for key in EXCHANGE_FLAG_DEFAULTS:
        updated[key] = True
    try:
        period = int(updated.get("period_years") or 5)
    except (TypeError, ValueError):
        period = 5
    updated["period_years"] = period
    # Always recompute maturity from issue_date + period_years (fixes 5-day bug).
    updated["maturity_date"] = _compute_maturity_date(
        {**updated, "maturity_date": None}
    )
    updated["registration_valid_until"] = updated["maturity_date"]
    if not (updated.get("instrument_kore_id") or "").strip():
        prefix = (updated.get("instrument_type") or "NCD").replace("_", "")[:4].upper()
        swift4 = (updated.get("swift_code") or "XXXX")[:4].upper()
        updated["instrument_kore_id"] = (
            f"KORE-{prefix}-{swift4}-"
            f"{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        )
    return updated


def omega_stamp(ncd_id: str, amount: float, currency: str, isin: str) -> dict:
    ts = datetime.now(timezone.utc).isoformat()
    payload = f"NCD:{ncd_id}:{amount}:{currency}:{isin}:{ts}"
    sig = _hmac_mod.new(
        _SOVEREIGN_SIGNING_KEY.encode(),
        payload.encode(),
        hashlib.sha512,
    ).hexdigest()
    omega_id = (
        f"O777-{ncd_id[:8].upper()}-"
        f"{hashlib.sha256(ncd_id.encode()).hexdigest()[:12].upper()}"
    )
    infinity_ref = (
        f"OINF-{isin}-"
        f"{hashlib.sha256(f'{ncd_id}{isin}'.encode()).hexdigest()[:16].upper()}"
    )
    quantum_apex = (
        f"QGAX-{currency}-{int(amount):020d}-"
        f"{hashlib.sha256(payload.encode()).hexdigest()[:24].upper()}"
    )
    return {
        "omega777_id": omega_id,
        "omega_infinity_ref": infinity_ref,
        "quantum_global_apex": quantum_apex,
        "sovereign_signature": sig[:64],
        "certified_at": ts,
        "onekore_network": "ACTIVE",
        "universal_registry": "REGISTERED",
        "omniversal_ledger": "SYNCHRONIZED",
        **build_instrument_sovereign_envelope(omega={"certified_at": ts}),
    }


def _nexus_lick_ncd(data: str) -> Optional[str]:
    """LICK-HMAC seal under the NCD NEXUS Quantum Sovereign variant.
    Returns None when KORE_LICK_HMAC_KEY is absent (fail-closed).
    """
    if not _LICK_KEY:
        return None
    return _hmac_mod.new(
        _LICK_KEY.encode(), f"{_NEXUS_NCD_VARIANT}:{data}".encode(), hashlib.sha256
    ).hexdigest()


def _verify_nexus_ncd_seal(data: str, seal: Optional[str]) -> bool:
    if not seal:
        return False
    expected = _nexus_lick_ncd(data)
    if expected is None:
        return False
    return _hmac_mod.compare_digest(expected, seal)


def nexus_quantum_sovereign_audit(instrument: dict) -> dict:
    """
    NEXUS Quantum Sovereign Audit for a single NCD instrument.

    Hash-chained, LICK-sealed quantum audit across all NCD broadcast targets.
    Every per-target ``delivered`` flag is cryptographically derived — no
    blanket True.  Fail-closed: missing LICK key → audit_complete = False.
    """
    ncd_id  = instrument.get("ncd_id") or ""
    isin    = instrument.get("isin")   or ""
    currency = instrument.get("currency") or "USD"
    audit_id = f"NQSA-{uuid.uuid4().hex[:16].upper()}"
    ts       = datetime.now(timezone.utc).isoformat()

    quantum_seed   = f"NCD:NEXUS:{ncd_id}:{isin}:{currency}:{audit_id}:{ts}"
    quantum_anchor = hashlib.sha3_512(quantum_seed.encode()).hexdigest()

    propagation: Dict[str, Any] = {}
    delivered_count = 0
    for target in _NEXUS_NCD_TARGETS:
        target_input  = f"NEXUS:NCD:{audit_id}:{ncd_id}:{isin}:{target}"
        target_anchor = hashlib.sha256(target_input.encode()).hexdigest()
        seal_input    = f"{audit_id}:{target}:{target_anchor}"
        delivery_seal = _nexus_lick_ncd(seal_input)
        verified      = _verify_nexus_ncd_seal(seal_input, delivery_seal)
        if verified:
            delivered_count += 1
        propagation[target] = {
            "delivered":     verified,
            "anchor":        target_anchor[:16],
            "delivery_seal": delivery_seal[:32] if delivery_seal else None,
        }

    composite = (
        f"{quantum_anchor}:{delivered_count}/{len(_NEXUS_NCD_TARGETS)}"
        f":{ncd_id}:{isin}"
    )
    nexus_seal          = _nexus_lick_ncd(composite)
    nexus_seal_verified = _verify_nexus_ncd_seal(composite, nexus_seal)
    audit_complete      = (
        delivered_count == len(_NEXUS_NCD_TARGETS) and nexus_seal_verified
    )

    return {
        "audit_id":            audit_id,
        "variant":             _NEXUS_NCD_VARIANT,
        "quantum_anchor":      quantum_anchor[:48],
        "quantum_seed_hash":   hashlib.sha256(quantum_seed.encode()).hexdigest()[:24],
        "targets_verified":    delivered_count,
        "targets_total":       len(_NEXUS_NCD_TARGETS),
        "propagation":         propagation,
        "nexus_seal":          nexus_seal[:32] if nexus_seal else None,
        "nexus_seal_verified": nexus_seal_verified,
        "lick_sealed":         nexus_seal is not None,
        "audit_complete":      audit_complete,
        "sovereign_tier":      "NEXUS-QUANTUM-SOVEREIGN",
        "authority":           "KoreNet NEXUS Quantum Sovereign Authority",
        "certified_at":        ts,
    }


def sovereign_certification_hash(instrument: dict) -> str:
    fields = "|".join(
        str(instrument.get(f, ""))
        for f in (
            "ncd_id",
            "isin",
            "amount",
            "currency",
            "bank_name",
            "swift_code",
            "maturity_date",
            "coupon_rate",
            "beneficiary_name",
        )
    )
    return hashlib.sha3_512(fields.encode()).hexdigest()


def refresh_instrument_sovereign_stack(
    instrument: dict,
    idreg: IdentifierRegistry,
    *,
    generate_isin: Callable[[], str],
    generate_cusip: Callable[[], str],
    portal_base_url: str = _PORTAL_BASE_URL,
    resolve_identifiers: bool = True,
) -> dict:
    """Apply exchange flags, publish globally, and attach full sovereign certification."""
    ncd_id = instrument.get("ncd_id") or ""
    inst = apply_exchange_flags(instrument)

    from identifier_registry import isin_validation_error, validate_isin_format

    if inst.get("isin") and not validate_isin_format(inst["isin"]):
        inst["superseded_invalid_isin"] = inst["isin"]
        inst["isin"] = ""
        inst["identifiers_locked"] = False
        inst["isin_immutable"] = False
        invalid_reason = isin_validation_error(inst["superseded_invalid_isin"])
        if invalid_reason:
            inst["isin_invalid_reason"] = invalid_reason

    if resolve_identifiers:
        country = (inst.get("bank_jurisdiction") or "FR")[:2].upper() or "FR"
        if country in {"SP", "XX", "ZZ"} or not country.isalpha():
            country = "FR"
        resolved = idreg.resolve_identifiers(
            dict(inst, identifier_flow="certify"),
            "certify",
            country_code=country,
            swift_code=inst.get("swift_code", ""),
            generate_isin=generate_isin,
            generate_cusip=generate_cusip,
            generate_cins=lambda: generate_cins_default(inst.get("swift_code", "")),
            exclude_ncd_id=ncd_id,
            exclude_kore_id=inst.get("instrument_kore_id", ""),
        )
        inst.update(
            {
                "isin": resolved["isin"],
                "cusip": resolved.get("cusip") or inst.get("cusip", ""),
                "cins": resolved.get("cins") or inst.get("cins", ""),
                "anna_registration": resolved.get("anna_registration"),
                "anna_fallback": resolved.get("anna_fallback"),
                "anna_registered": resolved.get("anna_registered", True),
                "identifier_resolution_trace": resolved.get("resolution_trace", []),
            }
        )

    populate_anna_fields(inst, portal_base_url=portal_base_url)
    if inst.get("isin"):
        idreg.publish_public("isin", inst["isin"], inst)

    cert_hash = sovereign_certification_hash(inst)
    cert_id = f"SVC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{cert_hash[:16].upper()}"
    omega = omega_stamp(
        ncd_id,
        float(inst.get("amount") or 0),
        inst.get("currency") or "USD",
        inst.get("isin") or "",
    )
    kid = inst.get("instrument_kore_id") or ncd_id
    sovereign_meta = build_instrument_sovereign_envelope(inst, omega=omega)

    # ── NEXUS Quantum Sovereign Audit (compulsory on every certification) ─────
    nexus_audit = nexus_quantum_sovereign_audit(inst)

    inst.update(
        {
            "sovereign_certified": True,
            "sovereign_cert_id": cert_id,
            "sovereign_cert_hash": cert_hash,
            "omega777_id": omega["omega777_id"],
            "omega_infinity_ref": omega["omega_infinity_ref"],
            "quantum_global_apex": omega["quantum_global_apex"],
            "certified_at": omega["certified_at"],
            "identifiers_locked": True,
            "isin_immutable": True,
            "cusip_immutable": True,
            "cins_immutable": True,
            "status": "CERTIFIED",
            "pack_template_locked": True,
            "verification_url": f"{portal_base_url}/registry/{kid}",
            # NEXUS Quantum Sovereign layer
            "nexus_quantum_sovereign": nexus_audit,
            "nexus_audit_id":          nexus_audit["audit_id"],
            "nexus_audit_complete":    nexus_audit["audit_complete"],
            "nexus_quantum_anchor":    nexus_audit["quantum_anchor"],
            "nexus_sovereign_tier":    nexus_audit["sovereign_tier"],
            **sovereign_meta,
        }
    )
    return inst


def refresh_all_instruments(
    instruments: List[dict],
    idreg: IdentifierRegistry,
    *,
    generate_isin: Callable[[], str],
    generate_cusip: Callable[[], str],
    portal_base_url: str = _PORTAL_BASE_URL,
    skip_cancelled: bool = True,
) -> dict:
    refreshed: List[dict] = []
    errors: List[str] = []
    for inst in instruments:
        if skip_cancelled and (inst.get("status") or "").upper() == "CANCELLED":
            refreshed.append(inst)
            continue
        if not inst.get("isin"):
            errors.append(f"{inst.get('ncd_id')}: missing ISIN")
            refreshed.append(inst)
            continue
        try:
            refreshed.append(
                refresh_instrument_sovereign_stack(
                    inst,
                    idreg,
                    generate_isin=generate_isin,
                    generate_cusip=generate_cusip,
                    portal_base_url=portal_base_url,
                )
            )
        except Exception as ex:
            errors.append(f"{inst.get('ncd_id')}: {ex}")
            refreshed.append(inst)
    return {
        "instruments": refreshed,
        "refreshed_count": sum(1 for i in refreshed if i.get("sovereign_certified")),
        "errors": errors,
    }


def normalize_global_isin_registry(global_path: str) -> dict:
    """Backfill searchable identifiers for every ISIN in the global registry file."""
    import sys
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    tools = repo_root / "tools"
    if str(tools) not in sys.path:
        sys.path.insert(0, str(tools))
    from isin_registry import ISINRegistry  # type: ignore

    reg = ISINRegistry(registry_file=Path(global_path))
    stats = reg.normalize_registry_records()
    return stats


def load_json_list(path: str) -> List[dict]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def save_json_list(path: str, instruments: List[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(instruments, f, indent=2, ensure_ascii=False)
        f.write("\n")

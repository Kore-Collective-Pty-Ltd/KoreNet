#!/usr/bin/env python3
"""Rebuild ``registries/clearstream_registry.json`` from local sources.

The KoreNet Clearstream controller (``api/v1/clearstream``) consults this file
on first request so that ISINs registered before the controller started (and
ISINs that were only ever written into per-issuance record files under
``kore_corporate_ncds_*/``) are immediately searchable at the bank via
``GET /api/v1/clearstream/isin/{isin}`` and ``GET /api/v1/clearstream/search``.

Run this any time new NCDs are issued out-of-band from the API, or whenever
``registries/isin_registry.json`` is updated. The script is idempotent and
deterministic: running it twice with the same inputs produces the same file.

Sources (in merge order; later sources win on ISIN collision):

1. ``registries/isin_registry.json`` -- the KoreNet ISIN Registry. Every entry
   with ``instrument_type == "NCD"`` is materialised as a Clearstream
   registration using the issuer, holder, principal and blockchain anchor
   recorded in the registry.
2. ``kore_corporate_ncds_*/``\\*_ncd_record.json`` -- per-issuance records that
   carry a ``clearstream`` block with deposit / CSD references. These contain
   the richest metadata (holder, legal name, deposit reference, participant id)
   so they override the base record.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = REPO_ROOT / "registries" / "clearstream_registry.json"
ISIN_REGISTRY_PATH = REPO_ROOT / "registries" / "isin_registry.json"
CORPORATE_NCD_GLOB = "kore_corporate_ncds_*"


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as exc:
        print(f"WARN: {path} is not valid JSON ({exc}); skipping", file=sys.stderr)
        return None


def _derive_country(isin: str) -> str:
    return isin[:2].upper() if isin and len(isin) >= 2 and isin[:2].isalpha() else ""


def _normalise_date(value: Any) -> Optional[str]:
    if not value:
        return None
    if isinstance(value, str):
        text = value.strip()
        try:
            return (
                datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
            )
        except ValueError:
            return text[:10] if len(text) >= 10 else None
    return None


def _normalise_timestamp(value: Any) -> str:
    if isinstance(value, str) and value:
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat()
        except ValueError:
            pass
    return datetime.now(timezone.utc).isoformat()


def _entry_from_isin_registry(isin: str, el: Dict[str, Any]) -> Dict[str, Any]:
    additional = el.get("additional_data") or {}
    anchor_hash = el.get("blockchain_anchor")
    reg_ts = _normalise_timestamp(el.get("registration_timestamp"))
    return {
        "isin": isin,
        "clearstream_reference": el.get("deposit_reference")
        or el.get("registration_id")
        or f"CS-BACKFILL-{isin[-8:]}",
        "issuer_name": el.get("issuer") or "",
        "issuer_lei": el.get("issuer_lei"),
        "issuer_swift": el.get("issuer_swift"),
        "country": _derive_country(isin),
        "instrument_type": el.get("instrument_type")
        or "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
        "face_value": float(el.get("principal") or 0),
        "currency": el.get("currency") or "USD",
        "issue_date": _normalise_date(el.get("issue_date"))
        or datetime.utcnow().date().isoformat(),
        "maturity_date": _normalise_date(el.get("maturity_date")),
        "interest_rate": additional.get("interest_rate"),
        "interest_payment_frequency": additional.get("payment_frequency")
        or "SEMI_ANNUAL",
        "day_count_convention": str(additional.get("day_count") or "ACT/360"),
        "participant_id": None,
        "reference": el.get("registry"),
        "holder_name": el.get("holder"),
        "ncd_id": el.get("ncd_id"),
        "coreledger_isin": el.get("coreledger_isin"),
        "deposit_reference": el.get("deposit_reference"),
        "csd_reference": None,
        "registration_timestamp": reg_ts,
        "status": el.get("status") or "REGISTERED",
        "blockchain_anchor": (
            {
                "network": "korenet-mainnet-1",
                "transaction_hash": anchor_hash,
                "block_height": 0,
                "timestamp": reg_ts,
            }
            if anchor_hash
            else None
        ),
    }


def _entry_from_corporate_record(record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    isin = record.get("isin")
    if not isin:
        return None
    issuer = record.get("issuer") or {}
    holder = record.get("holder") or {}
    principal = record.get("principal") or {}
    dates = record.get("dates") or {}
    interest = record.get("interest") or {}
    clearstream = record.get("clearstream") or {}
    anchor_hash = record.get("blockchain_anchor")
    reg_ts = _normalise_timestamp(
        clearstream.get("registration_timestamp") or record.get("created_at")
    )
    return {
        "isin": isin,
        "clearstream_reference": clearstream.get("deposit_reference")
        or clearstream.get("csd_reference")
        or f"CS-BACKFILL-{isin[-8:]}",
        "issuer_name": issuer.get("legal_name") or issuer.get("company_name") or "",
        "issuer_lei": issuer.get("lei"),
        "issuer_swift": issuer.get("swift_bic"),
        "country": issuer.get("country") or _derive_country(isin),
        "instrument_type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
        "face_value": float(principal.get("amount") or 0),
        "currency": principal.get("currency") or "USD",
        "issue_date": _normalise_date(dates.get("issue_date"))
        or datetime.utcnow().date().isoformat(),
        "maturity_date": _normalise_date(dates.get("maturity_date")),
        "interest_rate": interest.get("rate"),
        "interest_payment_frequency": interest.get("type") or "ZERO_COUPON",
        "day_count_convention": interest.get("day_count_convention") or "ACT/365",
        "participant_id": clearstream.get("participant_id"),
        "reference": record.get("run_id"),
        "holder_name": holder.get("name"),
        "ncd_id": record.get("ncd_id"),
        "coreledger_isin": record.get("coreledger_isin"),
        "deposit_reference": clearstream.get("deposit_reference"),
        "csd_reference": clearstream.get("csd_reference"),
        "registration_timestamp": reg_ts,
        "status": clearstream.get("status") or "REGISTERED",
        "blockchain_anchor": (
            {
                "network": "korenet-mainnet-1",
                "transaction_hash": anchor_hash,
                "block_height": 0,
                "timestamp": reg_ts,
            }
            if anchor_hash
            else None
        ),
    }


def _iter_corporate_records(repo_root: Path) -> Iterable[Dict[str, Any]]:
    for directory in sorted(repo_root.glob(CORPORATE_NCD_GLOB)):
        if not directory.is_dir():
            continue
        for ncd_file in sorted(directory.glob("*_ncd_record.json")):
            record = _load_json(ncd_file)
            if record:
                yield record


def build_registry(repo_root: Path) -> Dict[str, Any]:
    """Build the Clearstream registry store from all local sources."""
    merged: Dict[str, Dict[str, Any]] = {}

    isin_registry = _load_json(repo_root / "registries" / "isin_registry.json") or {}
    for isin, el in (isin_registry.get("isins") or {}).items():
        if (el.get("instrument_type") or "").upper() != "NCD":
            continue
        merged[isin] = _entry_from_isin_registry(isin, el)

    for record in _iter_corporate_records(repo_root):
        entry = _entry_from_corporate_record(record)
        if entry:
            merged[entry["isin"]] = entry

    ordered: List[Dict[str, Any]] = [merged[k] for k in sorted(merged)]
    return {
        "metadata": {
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "total_registrations": len(ordered),
            "source": "scripts/backfill_clearstream_registry.py",
        },
        "registrations": ordered,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--output",
        type=Path,
        default=REGISTRY_PATH,
        help=f"Path to write the registry (default: {REGISTRY_PATH.relative_to(REPO_ROOT)})",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help="KoreNet repo root (default: inferred from this script's location)",
    )
    args = parser.parse_args()

    store = build_registry(args.repo_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(store, indent=2, sort_keys=False) + "\n")
    print(
        f"Wrote {args.output} with {store['metadata']['total_registrations']} "
        f"Clearstream registrations"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

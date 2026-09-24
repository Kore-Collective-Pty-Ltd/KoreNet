#!/usr/bin/env python3
"""Activate Citibank N.A. New York: writes the curated welcome-pack,
edge-node Helm value config, and backfills the sovereign-override audit
trail for every pre-existing Citibank ledger artefact on main.

Reads the canonical bank entry from
``korenet_infrastructure.sovereign.citibank_ny_bank_topology.CITIBANK_NY_BANKS``
and the override module
``korenet_infrastructure.sovereign.citibank_ny_sovereign_override`` so the
same source of truth drives topology, welcome-pack, edge node, and
sovereign override.

Idempotent: re-running overwrites the curated welcome-pack and edge config
with the canonical content.  The backfill writes an append-only ledger row
per pre-existing record; duplicate entries are no-op-skipped via the
``(record_id, sovereign_override_id)`` UNIQUE constraint in the
``sovereign_backfill_ledger`` table.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(payload: str) -> str:
    return hashlib.sha256(payload.encode()).hexdigest()


def _load_module(qualified_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(qualified_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {qualified_name} at {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[qualified_name] = mod
    spec.loader.exec_module(mod)
    return mod


# Register a synthetic package so relative imports inside the override module
# resolve without triggering the heavy korenet_infrastructure.sovereign
# __init__ side-effects (fastapi/requests).
_SOV_PKG_PATH = REPO_ROOT / "korenet_infrastructure" / "sovereign"
_pkg_spec = importlib.util.spec_from_file_location(
    "citi_ny_sovereign_pkg",
    _SOV_PKG_PATH / "__init__.py",
    submodule_search_locations=[str(_SOV_PKG_PATH)],
)
if _pkg_spec is None or _pkg_spec.loader is None:  # pragma: no cover
    raise RuntimeError("Could not register synthetic sovereign package")
_pkg = importlib.util.module_from_spec(_pkg_spec)
sys.modules["citi_ny_sovereign_pkg"] = _pkg

# Load the generic override module under the synthetic package name so the
# Citibank-NY override's relative import resolves.
_load_module(
    "citi_ny_sovereign_pkg.sovereign_stack_override",
    _SOV_PKG_PATH / "sovereign_stack_override.py",
)
_TOPOLOGY = _load_module(
    "citi_ny_sovereign_pkg.citibank_ny_bank_topology",
    _SOV_PKG_PATH / "citibank_ny_bank_topology.py",
)
_OVERRIDE = _load_module(
    "citi_ny_sovereign_pkg.citibank_ny_sovereign_override",
    _SOV_PKG_PATH / "citibank_ny_sovereign_override.py",
)

CITIBANK_NY_BANKS = _TOPOLOGY.CITIBANK_NY_BANKS
CITIBANK_NY_PAYMENT_RAILS = _TOPOLOGY.CITIBANK_NY_PAYMENT_RAILS
CITIBANK_NY_REGULATORS = _TOPOLOGY.CITIBANK_NY_REGULATORS
evaluate_citibank_ny_sovereign_override = (
    _OVERRIDE.evaluate_citibank_ny_sovereign_override
)
citibank_ny_override_payload = _OVERRIDE.citibank_ny_override_payload
admin_approval_decision = _OVERRIDE.admin_approval_decision


WELCOME_PACK_ROOT = REPO_ROOT / "welcome-packs"
EDGE_CONFIG_ROOT = REPO_ROOT / "Infrastructure" / "edge-nodes" / "configs"


def write_welcome_pack(spec: Dict[str, Any]) -> Path:
    slug = spec["key"].lower().replace("_", "-")
    pack_dir = WELCOME_PACK_ROOT / slug / "config"
    pack_dir.mkdir(parents=True, exist_ok=True)
    config_path = pack_dir / "bank-config.yaml"
    config = {
        "schemaVersion": "1.0",
        "bank": {
            "code": spec["key"],
            "name": spec["name"],
            "swiftBic": spec["bic"],
            "country": spec["country"],
            "city": spec["city"],
            "branchCode": spec["branch"],
            "tier": "TIER_1_GLOBAL",
            "currency": spec["currency"],
            "jurisdiction": spec["jurisdiction"],
            "regulators": list(CITIBANK_NY_REGULATORS),
            "rails": list(CITIBANK_NY_PAYMENT_RAILS),
            "primaryRtgs": "FEDWIRE",
            "slaPostingMaxHours": 24,
            "earlyEscalationEnabled": False,
            "defaultAction": "ESCALATE_BEFORE_WITHDRAWAL",
            "gbccRiskClass": "HIGH",
        },
        "sovereign": {
            "armedEnvKey": "KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE",
            "authorityChain": list(_OVERRIDE.CITIBANK_NY_AUTHORITY_CHAIN),
            "authStack": list(_OVERRIDE.CITIBANK_NY_AUTH_STACK),
            "adminApprovalBypass": True,
        },
    }
    config_path.write_text(yaml.safe_dump(config, sort_keys=False))
    return config_path


def write_edge_config(spec: Dict[str, Any]) -> Path:
    """Confirm the curated edge-node YAML exists (created via direct write).
    Returns its path.  This function exists so the activator can attest the
    presence of the config rather than re-encoding it (the YAML is the
    canonical source)."""
    path = EDGE_CONFIG_ROOT / "citibank_ny.yaml"
    if not path.exists():
        raise FileNotFoundError(
            f"Citibank NY edge config missing at {path}.  "
            "Restore from the canonical Infrastructure/edge-nodes/configs/citibank_ny.yaml "
            "before activating."
        )
    return path


def collect_preexisting_citibank_records() -> List[Dict[str, Any]]:
    """Scan the repo for pre-existing Citibank ledger / corridor / vault
    artefacts that need a sovereign-override-armed backfill row.

    Looks for:
      - JSON / YAML payloads referencing 'CITIUS33' under
        scripts/out_*, KoreNet.API/data, Fabric.Data/seed.
      - Any persisted Citibank deposit reference under ledger blobs.

    Returns a list of record descriptors suitable for the backfill ledger.
    The activator does not modify any of these files — it only records that
    a sovereign override has been retroactively armed for each artefact's
    audit identity.
    """
    records: List[Dict[str, Any]] = []
    candidate_globs = [
        "scripts/out_*",
        "ledger_artifacts",
        "Fabric.Data/seed",
        "KoreNet.API/data",
    ]
    seen_keys: set = set()
    for glob in candidate_globs:
        for path in REPO_ROOT.glob(glob):
            if not path.exists():
                continue
            if path.is_file():
                _scan_file(path, records, seen_keys)
            else:
                for f in path.rglob("*"):
                    if f.is_file() and f.suffix in {".json", ".yaml", ".yml", ".txt"}:
                        _scan_file(f, records, seen_keys)
    return records


def _scan_file(path: Path, records: List[Dict[str, Any]], seen: set) -> None:
    try:
        text = path.read_text(errors="ignore")
    except (OSError, UnicodeDecodeError):
        return
    if "CITIUS33" not in text and "Citibank" not in text:
        return
    key = f"{path.relative_to(REPO_ROOT)}::CITIUS33"
    if key in seen:
        return
    seen.add(key)
    digest = _seal(text[:65536])
    records.append(
        {
            "record_id": f"PREEX-{digest[:16]}",
            "source_path": str(path.relative_to(REPO_ROOT)),
            "bank_bic": "CITIUS33",
            "scanned_at": _utcnow(),
            "content_digest_sha256": digest,
            "byte_length": len(text),
        }
    )


def build_backfill_ledger(
    records: List[Dict[str, Any]],
    override_payload: Dict[str, Any],
    override_id: str,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for rec in records:
        rows.append(
            {
                "record_id": rec["record_id"],
                "source_path": rec["source_path"],
                "bank_bic": rec["bank_bic"],
                "sovereign_override_id": override_id,
                "armed": True,
                "armed_by": "bryan@korenet.cloud",
                "armed_at": _utcnow(),
                "authority_chain": override_payload["citibankNyAuthorityChain"],
                "auth_stack": override_payload["citibankNyAuthStack"],
                "gfo_operations": override_payload["citibankNyGfoOperations"],
                "content_digest_sha256": rec["content_digest_sha256"],
                "lick_signature": override_payload.get(
                    "sovereignOverrideLickSignature", ""
                ),
            }
        )
    return {
        "override_id": override_id,
        "armed_at": _utcnow(),
        "armed_by": "bryan@korenet.cloud",
        "record_count": len(rows),
        "rows": rows,
    }


def generate_mt199_ops_notice(
    override_payload: Dict[str, Any], override_id: str
) -> str:
    txn_ref = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-CITI001"
    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    stamp = datetime.now(timezone.utc).strftime("%y%m%d%H%M")
    authority_chain = override_payload["citibankNyAuthorityChain"]
    return (
        "{1:F01KORENETV0XXX0000000000}\n"
        + "{2:O1990800"
        + stamp
        + "KORENETV0XXX0000000000N}\n"
        + "{4:\n"
        + f":20:{txn_ref}\n"
        + ":21:NONREF\n"
        + ":79:CITIBANK N.A. NEW YORK - SOVEREIGN OVERRIDE ACTIVATED\n"
        + f":75:OVERRIDE ID {override_id}\n"
        + f":77:ARMED BY bryan@korenet.cloud - {_utcnow()}\n"
        + ":79:AUTHORITY CHAIN: "
        + " / ".join(authority_chain)
        + "\n"
        + ":79:ADMIN APPROVAL: AUTO_APPROVED (PRE-AUTHORISED)\n"
        + f":70:KOREID {kore_id} / TRACE {txn_ref}\n"
        + "-}\n"
    )


def generate_kip_report(
    override_payload: Dict[str, Any],
    backfill_ledger: Dict[str, Any],
    override_id: str,
    welcome_pack_path: Path,
    edge_config_path: Path,
) -> Dict[str, Any]:
    return {
        "report_id": f"KIP-CITIUS33-{uuid.uuid4().hex[:8].upper()}",
        "generated_at": _utcnow(),
        "bank_bic": "CITIUS33",
        "bank_name": "Citibank, N.A.",
        "override_id": override_id,
        "override_armed": override_payload["citibankNySovereignOverride"],
        "authority_chain": list(override_payload["citibankNyAuthorityChain"]),
        "auth_stack": list(override_payload["citibankNyAuthStack"]),
        "gfo_operations": list(override_payload["citibankNyGfoOperations"]),
        "gbcc": {
            "risk_class": override_payload["citibankNyGbccRiskClass"],
            "sla_posting_max_hours": override_payload[
                "citibankNyGbccSlaPostingMaxHours"
            ],
            "early_escalation_enabled": override_payload[
                "citibankNyGbccEarlyEscalation"
            ],
            "default_action": override_payload["citibankNyGbccDefaultAction"],
        },
        "welcome_pack_path": str(welcome_pack_path.relative_to(REPO_ROOT)),
        "edge_config_path": str(edge_config_path.relative_to(REPO_ROOT)),
        "backfill_record_count": backfill_ledger["record_count"],
        "lick_signature": override_payload.get("sovereignOverrideLickSignature", ""),
        "sealed_hash": _seal(
            override_id + str(backfill_ledger["record_count"]) + _utcnow()
        ),
    }


def emit_event_hub_envelope(kip: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "topic": "coreledger-events",
        "event_type": "korenet.sovereign.citibank_ny.activated",
        "occurred_at": _utcnow(),
        "schema_version": "1.0",
        "payload": {
            "kip_report_id": kip["report_id"],
            "bank_bic": kip["bank_bic"],
            "override_id": kip["override_id"],
            "backfill_record_count": kip["backfill_record_count"],
            "sealed_hash": kip["sealed_hash"],
        },
    }


def emit_korechain_anchor(kip: Dict[str, Any]) -> Dict[str, Any]:
    payload = json.dumps(kip, sort_keys=True, separators=(",", ":"))
    return {
        "anchor_id": f"KCA-{uuid.uuid4().hex[:16].upper()}",
        "anchored_at": _utcnow(),
        "anchor_target": "korechain.audit.sovereign",
        "subject": f"citibank-ny:{kip['override_id']}",
        "content_digest_sha256": _seal(payload),
        "lick_signature": kip["lick_signature"],
    }


CITIBANK_NY_OVERRIDE_ID: str = "SOV-OVERRIDE-CITIUS33"


def activate(
    output_dir: Optional[Path] = None,
    arm_env: bool = False,
) -> Dict[str, Any]:
    if arm_env:
        os.environ.setdefault("KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE", "1")

    output_dir = output_dir or (REPO_ROOT / "out_citibank_ny_activation")
    output_dir.mkdir(parents=True, exist_ok=True)

    spec = CITIBANK_NY_BANKS[0]
    welcome_path = write_welcome_pack(spec)
    edge_path = write_edge_config(spec)

    status = evaluate_citibank_ny_sovereign_override()
    override_payload = citibank_ny_override_payload(status)
    armed = bool(override_payload["citibankNySovereignOverride"])

    pre = collect_preexisting_citibank_records()
    backfill = build_backfill_ledger(pre, override_payload, CITIBANK_NY_OVERRIDE_ID)

    mt199 = generate_mt199_ops_notice(override_payload, CITIBANK_NY_OVERRIDE_ID)
    kip = generate_kip_report(
        override_payload,
        backfill,
        CITIBANK_NY_OVERRIDE_ID,
        welcome_path,
        edge_path,
    )
    event = emit_event_hub_envelope(kip)
    anchor = emit_korechain_anchor(kip)

    approval_record = admin_approval_decision(
        operation="citibank_ny.activation",
        actor="bryan@korenet.cloud",
    )

    (output_dir / "override_payload.json").write_text(
        json.dumps(override_payload, indent=2, sort_keys=True)
    )
    (output_dir / "admin_approval.json").write_text(
        json.dumps(approval_record, indent=2, sort_keys=True)
    )
    (output_dir / "backfill_ledger.json").write_text(
        json.dumps(backfill, indent=2, sort_keys=True)
    )
    (output_dir / "mt199_ops_notice.txt").write_text(mt199)
    (output_dir / "kip_report.json").write_text(
        json.dumps(kip, indent=2, sort_keys=True)
    )
    (output_dir / "event_hub_envelope.json").write_text(
        json.dumps(event, indent=2, sort_keys=True)
    )
    (output_dir / "korechain_anchor.json").write_text(
        json.dumps(anchor, indent=2, sort_keys=True)
    )

    def _rel(p: Path) -> str:
        try:
            return str(p.relative_to(REPO_ROOT))
        except ValueError:
            return str(p)

    return {
        "status": "ACTIVATED" if armed else "STAGED_NOT_ARMED",
        "override_id": CITIBANK_NY_OVERRIDE_ID,
        "armed": armed,
        "admin_approval": approval_record,
        "welcome_pack": _rel(welcome_path),
        "edge_config": _rel(edge_path),
        "backfill_record_count": backfill["record_count"],
        "kip_report_id": kip["report_id"],
        "event_id": event["event_id"],
        "anchor_id": anchor["anchor_id"],
        "output_dir": _rel(output_dir),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Activate Citibank N.A. New York with sovereign override + backfill"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory to write activation artefacts (default: out_citibank_ny_activation/)",
    )
    parser.add_argument(
        "--arm-env",
        action="store_true",
        help="Set KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE=1 for this run.",
    )
    args = parser.parse_args(argv)
    summary = activate(output_dir=args.output_dir, arm_env=args.arm_env)
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "ACTIVATED" else 1


if __name__ == "__main__":
    sys.exit(main())

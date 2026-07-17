#!/usr/bin/env python3
"""Activate all 28 Uganda banks: writes curated welcome-packs (TIER_1_REGIONAL),
edge-node Helm value configs, and the BOU compliance routes registry.

Reads the canonical bank list from
``korenet_infrastructure.sovereign.uganda_bank_topology.UG_BANKS_28``
so the same source of truth drives topology, welcome-packs, edge nodes,
and compliance.

Idempotent: re-running overwrites the curated welcome-packs and edge configs
with the canonical content.  Removes superseded auto-gen welcome-packs at
``welcome-packs/<bic-lower>/`` if a curated entry now owns the BIC.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

# Load the topology module directly without triggering the heavy
# ``korenet_infrastructure.sovereign.__init__`` side-effect imports (which
# pull in fastapi / requests / etc.).  The activator only needs the data
# constants, not the orchestrator wiring.
import importlib.util  # noqa: E402

_TOPOLOGY_PATH = (
    REPO_ROOT / "korenet_infrastructure" / "sovereign" / "uganda_bank_topology.py"
)
_spec = importlib.util.spec_from_file_location(
    "uganda_bank_topology_isolated", _TOPOLOGY_PATH
)
if _spec is None or _spec.loader is None:  # pragma: no cover
    raise RuntimeError(f"Could not locate uganda_bank_topology at {_TOPOLOGY_PATH}")
_topology = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _topology
_spec.loader.exec_module(_topology)

UG_BANKS_28 = _topology.UG_BANKS_28
UG_CURRENCY = _topology.UG_CURRENCY
UG_JURISDICTION = _topology.UG_JURISDICTION
UG_PAYMENT_RAILS = _topology.UG_PAYMENT_RAILS
UG_REGULATORS = _topology.UG_REGULATORS

# Load the sovereign override module the same isolated way so the edge-node
# configs source the canonical authority chain (and stay in sync with the
# runtime override evaluator).
_OVERRIDE_PATH = (
    REPO_ROOT / "korenet_infrastructure" / "sovereign" / "uganda_sovereign_override.py"
)
_GENERIC_OVERRIDE_PATH = (
    REPO_ROOT / "korenet_infrastructure" / "sovereign" / "sovereign_stack_override.py"
)
# The Uganda override module uses ``from .sovereign_stack_override import ...``,
# so the parent package needs to be registered before we exec it.  We register
# a stub package pointing at the sovereign directory and pre-load the generic
# override module under the same name.
_SOV_PKG_PATH = REPO_ROOT / "korenet_infrastructure" / "sovereign"
_pkg_spec = importlib.util.spec_from_file_location(
    "uganda_sovereign_pkg",
    _SOV_PKG_PATH / "__init__.py",
    submodule_search_locations=[str(_SOV_PKG_PATH)],
)
if _pkg_spec is None or _pkg_spec.loader is None:  # pragma: no cover
    raise RuntimeError(f"Could not locate sovereign package at {_SOV_PKG_PATH}")
# We do NOT exec the package __init__ — we just register the name so relative
# imports resolve.  The override module only needs sibling-module access.
_pkg = importlib.util.module_from_spec(_pkg_spec)
sys.modules["uganda_sovereign_pkg"] = _pkg

_generic_spec = importlib.util.spec_from_file_location(
    "uganda_sovereign_pkg.sovereign_stack_override", _GENERIC_OVERRIDE_PATH
)
if _generic_spec is None or _generic_spec.loader is None:  # pragma: no cover
    raise RuntimeError("Could not locate sovereign_stack_override module")
_generic = importlib.util.module_from_spec(_generic_spec)
sys.modules["uganda_sovereign_pkg.sovereign_stack_override"] = _generic
_generic_spec.loader.exec_module(_generic)

_override_spec = importlib.util.spec_from_file_location(
    "uganda_sovereign_pkg.uganda_sovereign_override", _OVERRIDE_PATH
)
if _override_spec is None or _override_spec.loader is None:  # pragma: no cover
    raise RuntimeError(
        f"Could not locate uganda_sovereign_override at {_OVERRIDE_PATH}"
    )
_override = importlib.util.module_from_spec(_override_spec)
sys.modules["uganda_sovereign_pkg.uganda_sovereign_override"] = _override
_override_spec.loader.exec_module(_override)

UG_AUTHORITY_CHAIN = _override.UG_AUTHORITY_CHAIN

WELCOME_PACKS_DIR = REPO_ROOT / "welcome-packs"
EDGE_CONFIGS_DIR = REPO_ROOT / "Infrastructure" / "edge-nodes" / "configs"

ABOR_PLACEHOLDER = "ABOR"

# Curated tier ceilings (single-transaction, daily, weekly) per BOU SLA.
TIER_LIMITS: Dict[str, Dict[str, Any]] = {
    "CENTRAL_BANK": {
        "single": 50_000_000_000.00,
        "daily": 200_000_000_000.00,
        "weekly": 1_000_000_000_000.00,
        "multi_sig": 5,
        "sla_hours": 2,
        "early_escalation": True,
        "risk_class": "SOVEREIGN",
        "compliance_level": "TIER_0_CENTRAL_BANK",
    },
    "TIER_1": {
        "single": 5_000_000_000.00,
        "daily": 20_000_000_000.00,
        "weekly": 100_000_000_000.00,
        "multi_sig": 3,
        "sla_hours": 6,
        "early_escalation": True,
        "risk_class": "MEDIUM",
        "compliance_level": "TIER_1_REGIONAL",
    },
    "TIER_2_DFI": {
        "single": 2_000_000_000.00,
        "daily": 10_000_000_000.00,
        "weekly": 50_000_000_000.00,
        "multi_sig": 3,
        "sla_hours": 12,
        "early_escalation": False,
        "risk_class": "MEDIUM_LOW",
        "compliance_level": "TIER_1_REGIONAL",
    },
}


def slug_of(spec: Dict[str, Any]) -> str:
    """Canonical welcome-pack slug for a UG bank."""
    return spec["key"].lower().replace("_", "-")


def edge_slug_of(spec: Dict[str, Any]) -> str:
    """Canonical edge-node config slug ``uganda_<bank>.yaml`` (filenames keep
    underscores, matching the bank ``key`` casing lowercased)."""
    return f"uganda_{spec['key'].lower()}"


def yaml_dump(data: Dict[str, Any]) -> str:
    return yaml.safe_dump(data, sort_keys=False, default_flow_style=False, width=120)


def build_welcome_pack(spec: Dict[str, Any]) -> Dict[str, Any]:
    swift = spec["bic"]
    if ABOR_PLACEHOLDER in swift.upper():
        raise ValueError(
            f"BIC {swift!r} for {spec['key']} contains '{ABOR_PLACEHOLDER}' — "
            "resolve against the official SWIFT directory before activation."
        )
    tier_cfg = TIER_LIMITS[spec["tier"]]
    rails = list(UG_PAYMENT_RAILS)
    regulators = list(UG_REGULATORS)
    return {
        "bank": {
            "name": spec["name"],
            "swiftCode": swift,
            "branchCode": spec["branch"],
            "country": "UG",
            "currency": UG_CURRENCY,
            "jurisdiction": UG_JURISDICTION,
            "riskClass": tier_cfg["risk_class"],
            "slaPostingMaxHours": tier_cfg["sla_hours"],
            "earlyEscalationEnabled": tier_cfg["early_escalation"],
        },
        "integration": {
            "apiEndpoint": "https://api.korenet.cloud",
            "vaultType": "INSTITUTIONAL",
            "complianceLevel": tier_cfg["compliance_level"],
            "weeklyLimit": tier_cfg["weekly"],
            "dailyLimit": tier_cfg["daily"],
            "singleTransactionLimit": tier_cfg["single"],
            "multiSigThreshold": tier_cfg["multi_sig"],
        },
        "paymentRails": [{"type": r, "enabled": True} for r in rails],
        "regulators": regulators,
        "branding": {
            "primaryColorHex": "#FCDC04",
            "secondaryColorHex": "#000000",
        },
    }


def build_edge_node_config(spec: Dict[str, Any]) -> Dict[str, Any]:
    tier_cfg = TIER_LIMITS[spec["tier"]]
    bank_slug = slug_of(spec)
    return {
        "bank": {
            "code": spec["key"],
            "name": spec["name"],
            "swiftBic": spec["bic"],
            "bouLicense": f"BOU-LIC-{spec['key']}",
            "tier": "premium" if spec["tier"] == "CENTRAL_BANK" else "standard",
        },
        "replicaCount": 3 if spec["tier"] == "CENTRAL_BANK" else 2,
        "edgeNode": {
            "centralCluster": {
                "endpoint": "https://api.korenet.cloud",
                "grpcEndpoint": "grpc.korenet.cloud:443",
                "tunnelType": "wireguard",
                "heartbeatIntervalSeconds": 30,
            },
            "compliance": {
                "bouEnabled": True,
                "fiaEnabled": True,
                "urbraEnabled": True,
                "cmaEnabled": True,
                "dataResidency": "UG",
                "auditRetentionDays": 1825,
                "realTimeReporting": True,
                "reportingEndpoint": "https://reporting.bou.or.ug/api/v2",
                "fiaReportingEndpoint": "https://reporting.fia.go.ug/api/v1",
            },
            "transactionRelay": {
                "maxTpsPerBank": 10000 if spec["tier"] != "CENTRAL_BANK" else 25000,
                "batchSize": 100,
                "retryAttempts": 3,
                "timeoutMs": 5000,
                "iso20022Enabled": True,
                "swiftEnabled": True,
            },
            "dataSovereignty": {
                "encryptionAtRest": True,
                "encryptionInTransit": True,
                "keyRotationHours": 24,
                "dataClassification": "confidential",
                "crossBorderBlocked": True,
            },
            "routing": {
                "enforceJurisdictionRouting": True,
                "allowTransitNodes": True,
                "maxIntermediaryHops": 3,
                "defaultSettlementCurrency": UG_CURRENCY,
                "rails": list(UG_PAYMENT_RAILS),
                "primaryRtgs": "UNISS",
                "centralHub": "UGBAUGKA",
            },
            "sovereignOverride": {
                "armedEnvKey": "KORENET_UG_SOVEREIGN_OVERRIDE",
                # Must mirror UG_AUTHORITY_CHAIN in
                # korenet_infrastructure/sovereign/uganda_sovereign_override.py.
                "authorityChain": list(UG_AUTHORITY_CHAIN),
                "adminApprovalBypass": True,
            },
            "health": {
                "livenessPath": "/health/live",
                "readinessPath": "/health/ready",
                "startupPath": "/health/startup",
                "periodSeconds": 10,
                "failureThreshold": 3,
            },
        },
        "ingress": {
            "hosts": [
                {
                    "host": f"{bank_slug}.edge.korenet.cloud",
                    "paths": [{"path": "/", "pathType": "Prefix"}],
                }
            ],
            "tls": [
                {
                    "secretName": f"{bank_slug}-edge-tls",
                    "hosts": [f"{bank_slug}.edge.korenet.cloud"],
                }
            ],
        },
        "database": {
            "host": f"pg-korenet-edge-{bank_slug}.postgres.database.azure.com",
            "name": f"db-edge-ledger-{bank_slug}",
        },
        "resources": {
            "limits": {
                "cpu": "4000m" if spec["tier"] == "CENTRAL_BANK" else "2000m",
                "memory": "8Gi" if spec["tier"] == "CENTRAL_BANK" else "4Gi",
            },
            "requests": {
                "cpu": "1000m" if spec["tier"] == "CENTRAL_BANK" else "500m",
                "memory": "2Gi" if spec["tier"] == "CENTRAL_BANK" else "1Gi",
            },
        },
    }


def build_compliance_routes_registry() -> Dict[str, Any]:
    """Top-level compliance routes file referenced by ingress + reporting."""
    return {
        "country": "UG",
        "currency": UG_CURRENCY,
        "jurisdiction": UG_JURISDICTION,
        "centralBank": {
            "name": "Bank of Uganda",
            "bic": "UGBAUGKA",
            "endpoint": "https://reporting.bou.or.ug/api/v2",
            "rtgs": "UNISS",
        },
        "regulators": [
            {
                "code": "BOU",
                "name": "Bank of Uganda",
                "endpoint": "https://reporting.bou.or.ug/api/v2",
                "scope": "banking_supervision_aml_rtgs",
            },
            {
                "code": "FIA",
                "name": "Financial Intelligence Authority",
                "endpoint": "https://reporting.fia.go.ug/api/v1",
                "scope": "aml_cft_str_ctr",
            },
            {
                "code": "URBRA",
                "name": "Uganda Retirement Benefits Regulatory Authority",
                "endpoint": "https://reporting.urbra.go.ug/api/v1",
                "scope": "retirement_funds_supervision",
            },
            {
                "code": "CMA",
                "name": "Capital Markets Authority Uganda",
                "endpoint": "https://reporting.cmauganda.co.ug/api/v1",
                "scope": "capital_markets_supervision",
            },
        ],
        "paymentRails": [
            {
                "code": "UNISS",
                "name": "Uganda National Interbank Settlement System",
                "operator": "Bank of Uganda",
                "type": "RTGS",
                "priority": 1,
            },
            {
                "code": "EFT",
                "name": "Bankers Electronic Funds Transfer",
                "operator": "Uganda Bankers Association",
                "type": "DEFERRED_NET_SETTLEMENT",
                "priority": 2,
            },
            {
                "code": "RTGS",
                "name": "Real-Time Gross Settlement (UNISS underlying)",
                "operator": "Bank of Uganda",
                "type": "RTGS",
                "priority": 3,
            },
            {
                "code": "EAPS",
                "name": "East African Payment System",
                "operator": "EAC Central Banks",
                "type": "REGIONAL_RTGS",
                "priority": 4,
            },
            {
                "code": "PAPSS",
                "name": "Pan-African Payment and Settlement System",
                "operator": "Afreximbank",
                "type": "CONTINENTAL_RTGS",
                "priority": 5,
            },
            {
                "code": "SWIFT",
                "name": "SWIFT MT/MX correspondent banking",
                "operator": "SWIFT SC",
                "type": "INTERNATIONAL",
                "priority": 6,
            },
        ],
        "edgeNodes": [
            {
                "bankKey": spec["key"],
                "bic": spec["bic"],
                "hostname": f"{slug_of(spec)}.edge.korenet.cloud",
                "tier": spec["tier"],
                "status": spec["status"],
            }
            for spec in UG_BANKS_28
        ],
        "sovereignOverride": {
            "envKey": "KORENET_UG_SOVEREIGN_OVERRIDE",
            "module": ("korenet_infrastructure.sovereign.uganda_sovereign_override"),
            "adminApprovalBypass": True,
        },
    }


def write_welcome_packs(dry_run: bool = False) -> Dict[str, Any]:
    written = 0
    deleted_autogen = 0
    for spec in UG_BANKS_28:
        slug = slug_of(spec)
        pack_dir = WELCOME_PACKS_DIR / slug / "config"
        pack_dir.mkdir(parents=True, exist_ok=True)
        pack_path = pack_dir / "bank-config.yaml"
        if not dry_run:
            pack_path.write_text(yaml_dump(build_welcome_pack(spec)), encoding="utf-8")
        written += 1
        autogen_dir = WELCOME_PACKS_DIR / spec["bic"].lower()
        if autogen_dir != WELCOME_PACKS_DIR / slug and autogen_dir.exists():
            if not dry_run:
                shutil.rmtree(autogen_dir)
            deleted_autogen += 1
    return {"welcome_packs_written": written, "autogen_dirs_removed": deleted_autogen}


def write_edge_configs(dry_run: bool = False) -> Dict[str, Any]:
    EDGE_CONFIGS_DIR.mkdir(parents=True, exist_ok=True)
    written = 0
    for spec in UG_BANKS_28:
        slug = edge_slug_of(spec)
        path = EDGE_CONFIGS_DIR / f"{slug}.yaml"
        if not dry_run:
            path.write_text(yaml_dump(build_edge_node_config(spec)), encoding="utf-8")
        written += 1
    routes_path = EDGE_CONFIGS_DIR / "uganda_compliance_routes.yaml"
    if not dry_run:
        routes_path.write_text(
            yaml_dump(build_compliance_routes_registry()), encoding="utf-8"
        )
    return {
        "edge_node_configs_written": written,
        "compliance_routes_written": 1,
        "compliance_routes_path": str(routes_path.relative_to(REPO_ROOT)),
    }


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Plan without writing.")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON summary to stdout.",
    )
    args = parser.parse_args(argv)

    wp = write_welcome_packs(dry_run=args.dry_run)
    edge = write_edge_configs(dry_run=args.dry_run)

    summary = {
        "country": "UG",
        "banks": len(UG_BANKS_28),
        "central_bank": "UGBAUGKA (Bank of Uganda)",
        "welcome_packs": wp,
        "edge_nodes": edge,
        "dry_run": args.dry_run,
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print("Uganda bank activation:")
        for k, v in summary.items():
            print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

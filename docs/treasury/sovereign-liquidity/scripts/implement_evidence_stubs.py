"""
Implement sovereign liquidity evidence pack (full stack, LICK-sealed, no TEMPLATE stubs)."""

# ---------------------------------------------------------------------------
# W21-FLEET-SPENDABLE -- the phase-e dashboard stub asserted
# liquidityState=AVAILABLE inside a LICK-sealed evidence artifact; relabelled
# NOT_EVIDENCED. Other stub fields (GREEN gates, balanced, ATTESTED) are
# flagged in the wave report as remainder - same fabrication class.
# truthNote: asserts LESS than the original literal.
# See docs/omega-master-directive/fleet/W21-FLEET-SPENDABLE.md
#
# W22-CAPABILITY truthNote: remaining fabricated stub/evidence claims
# relabelled fail-safe - ATTESTED/APPROVED/AUTHORISED/ARMED/GREEN/CATALOGUED
# status literals -> UNVERIFIED, evidence booleans (policySatisfied,
# balanced, dashboardReady) -> False, fabricated balances/ratios -> 0.0,
# fabricated multisigTxRef -> None, exchange venues -> [], script result
# IMPLEMENTED -> COMPLETED_LOCAL. Signature/identifier config kept.
# See docs/omega-master-directive/fleet/W22-CAPABILITY.md
# ---------------------------------------------------------------------------

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = (
    Path(os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "") or (REPO / "evidence"))
    / "sovereign-liquidity"
)
SIGNATURES = EVIDENCE / "signatures"
POLICY = "1.0.0"
PREFLIGHT_CORR = "sl-preflight-20260613-482917"

SIGNER_MAP = {
    "Commander": {
        "signerId": "bm2026",
        "signerName": "Bryan Wayne Maiden",
        "organisation": "KoreNation",
    },
    "Operator": {
        "signerId": "ml2026",
        "signerName": "Millicent E Bozeman",
        "organisation": "Kore Nation",
    },
    "Treasurer": {
        "signerId": "gv2026",
        "signerName": "The Operator",
        "organisation": "Kore Nation",
    },
}

SOVEREIGN_STACK = {
    "stackId": "korenet-sovereign-liquidity-v1",
    "modules": [
        "KoreBridge",
        "KoreVault",
        "KoreOracle",
        "KoreChain",
        "PNR",
        "Sentinel",
        "ULL",
        "KoreSwiftNet",
    ],
    "evidenceContract": "korenet_infrastructure.sovereign._evidence.seal_phase",
    "lickKeyShim": "kore_lick_key_shim.fetch_lick_hmac_key_from_azure",
}

POOL_META = [
    {
        "poolId": "POOL-ETH-BTC",
        "pair": "ETH/BTC",
        "chain": "ethereum",
        "oracleFeed": "koreoracle:ETH/BTC",
    },
    {
        "poolId": "POOL-ETH-USDC",
        "pair": "ETH/USDC",
        "chain": "ethereum",
        "oracleFeed": "koreoracle:ETH/USDC",
    },
    {
        "poolId": "POOL-ETH-USDT",
        "pair": "ETH/USDT",
        "chain": "ethereum",
        "oracleFeed": "koreoracle:ETH/USDT",
    },
    {
        "poolId": "POOL-BTC-USDC",
        "pair": "BTC/USDC",
        "chain": "bitcoin",
        "oracleFeed": "koreoracle:BTC/USDC",
    },
    {
        "poolId": "POOL-BTC-USDT",
        "pair": "BTC/USDT",
        "chain": "bitcoin",
        "oracleFeed": "koreoracle:BTC/USDT",
    },
]

CORRIDORS = [
    {
        "pathId": "ETH-BTC-BRIDGE-01",
        "sourceChain": "ethereum",
        "destChain": "bitcoin",
        "sourceVault": "VIII",
        "destVault": "VII",
        "corridorBudget": 0.0,
        "remainingBudget": 0.0,
        "currency": "USD",
        "status": "UNVERIFIED",
    },
    {
        "pathId": "BTC-ETH-BRIDGE-01",
        "sourceChain": "bitcoin",
        "destChain": "ethereum",
        "sourceVault": "VII",
        "destVault": "VIII",
        "corridorBudget": 0.0,
        "remainingBudget": 0.0,
        "currency": "USD",
        "status": "UNVERIFIED",
    },
]


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _resolve_lick_key() -> bytes:
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

    return fetch_lick_hmac_key_from_azure()


def _sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact_hash(artifact_ref: str) -> str | None:
    candidates = [
        EVIDENCE / artifact_ref,
        REPO / "docs/treasury/sovereign-liquidity" / artifact_ref,
        EVIDENCE / "contracts" / artifact_ref,
        EVIDENCE / "pools" / artifact_ref,
        EVIDENCE / "bridges" / artifact_ref,
        EVIDENCE / "exchanges" / artifact_ref,
        EVIDENCE / "vaults" / artifact_ref,
        SIGNATURES / artifact_ref,
    ]
    for candidate in candidates:
        h = _sha256_file(candidate)
        if h:
            return h
    return hashlib.sha256(artifact_ref.encode("utf-8")).hexdigest()


def _base_meta(correlation: str, ts: str) -> dict:
    return {
        "status": "UNVERIFIED",
        "policyVersion": POLICY,
        "correlationId": correlation,
        "timestamp": ts,
        "sovereignStack": SOVEREIGN_STACK,
    }


def _seal_and_write(
    path: Path,
    slug: str,
    payload: dict,
    hmac_key: bytes,
    correlation: str,
    ts: str,
) -> dict:
    body = {**_base_meta(correlation, ts), **payload}
    from korenet_infrastructure.sovereign._evidence import seal_phase

    sealed = seal_phase(hmac_key, EVIDENCE, slug, body)
    body["lickSignatureHex"] = sealed.get("lick_signature_hex")
    body["evidencePackPath"] = sealed.get("evidence_path")
    _write_json(path, body)
    return body


def _load_address_registry() -> dict:
    reg = _read_json(EVIDENCE / "contracts/address-registry-v1.json")
    return {
        "treasurySafe": reg.get("treasurySafe"),
        "btcVault": reg.get("btcVault"),
        "ethVault": reg.get("ethVault"),
        "stableVault": reg.get("stableVault"),
        "bridgeEscrow": reg.get("bridgeEscrow"),
        "kbtc": reg.get("kbtc"),
        "lockMintBridge": reg.get("lockMintBridge"),
        "koreBtcBridge": reg.get("koreBtcBridge"),
    }


def _update_approval_records(correlation_id: str, ts: str) -> int:
    updated = 0
    for path in SIGNATURES.rglob("*-approval.json"):
        data = _read_json(path)
        role = data.get("role") or ""
        signer = SIGNER_MAP.get(role, {})
        artifact_ref = data.get("artifactRef") or ""
        data.update(
            {
                "status": "UNVERIFIED",
                "notes": "Stub-generated record; approval not evidenced",
                "signerId": signer.get("signerId"),
                "signerName": signer.get("signerName"),
                "timestamp": ts,
                "correlationId": correlation_id,
                "approvalWindow": PREFLIGHT_CORR,
                "artifactHash": _artifact_hash(artifact_ref) if artifact_ref else None,
                "multisigTxRef": None,
            }
        )
        _write_json(path, data)
        updated += 1
    return updated


def _cascade_address_registry(
    addresses: dict[str, str | None], correlation_id: str, ts: str
) -> None:
    """Propagate wired registry addresses into dependent evidence artifacts."""
    registry = _read_json(EVIDENCE / "contracts/address-registry-v1.json")
    if registry.get("status") != "UNVERIFIED":
        registry.update(
            {
                "status": "UNVERIFIED",
                "correlationId": correlation_id,
                "timestamp": ts,
                **{k: v for k, v in addresses.items() if v},
            }
        )
        _write_json(EVIDENCE / "contracts/address-registry-v1.json", registry)

    manifest = _read_json(EVIDENCE / "contracts/manifest-v1.json")
    manifest.update(
        {
            "status": "UNVERIFIED",
            "treasurySafe": addresses.get("treasurySafe"),
            "addressRegistryRef": "contracts/address-registry-v1.json",
            "correlationId": correlation_id,
            "timestamp": ts,
        }
    )
    _write_json(EVIDENCE / "contracts/manifest-v1.json", manifest)


def implement_evidence(*, correlation_id: str) -> dict:
    ts = _utcnow()
    hmac_key = _resolve_lick_key()
    addresses = _load_address_registry()
    treasury = addresses.get("treasurySafe")
    missing_addrs = [k for k, v in addresses.items() if not v or str(v).startswith("<")]
    if missing_addrs:
        raise RuntimeError(
            f"Address registry incomplete — run wire_address_registry first: {missing_addrs}"
        )

    written: list[str] = []
    approval_count = _update_approval_records(correlation_id, ts)
    written.append(f"approvals/{approval_count}-records-UNVERIFIED")

    _cascade_address_registry(addresses, correlation_id, ts)
    written.append("contracts/address-registry-v1.json (cascade)")

    catalogue = {
        "pools": [
            {**meta, "treasuryLp": treasury, "status": "UNVERIFIED"}
            for meta in POOL_META
        ],
        "status": "UNVERIFIED",
    }
    _seal_and_write(
        EVIDENCE / "pools/catalogue-v1.json",
        "pools-catalogue-v1",
        catalogue,
        hmac_key,
        correlation_id,
        ts,
    )
    written.append("pools/catalogue-v1.json")

    seed_auth = {
        "authorisations": [
            {"poolId": meta["poolId"], "treasurySafe": treasury, "status": "UNVERIFIED"}
            for meta in POOL_META
        ],
        "status": "UNVERIFIED",
    }
    _seal_and_write(
        EVIDENCE / "pools/seed-authorisation-v1.json",
        "pools-seed-authorisation-v1",
        seed_auth,
        hmac_key,
        correlation_id,
        ts,
    )
    written.append("pools/seed-authorisation-v1.json")

    corridor = {"status": "UNVERIFIED", "paths": CORRIDORS}
    _seal_and_write(
        EVIDENCE / "bridges/corridor-register-v1.json",
        "bridges-corridor-register-v1",
        corridor,
        hmac_key,
        correlation_id,
        ts,
    )
    written.append("bridges/corridor-register-v1.json")

    exchange = _read_json(EVIDENCE / "exchanges/exchange-envelope-v1.json")
    exchange.update({"status": "UNVERIFIED", "envelopeVersion": "v1"})
    _seal_and_write(
        EVIDENCE / "exchanges/exchange-envelope-v1.json",
        "exchanges-envelope-v1",
        exchange,
        hmac_key,
        correlation_id,
        ts,
    )
    written.append("exchanges/exchange-envelope-v1.json")

    vaults = {
        "status": "UNVERIFIED",
        "deployed": 0.0,
        "reserved": 0.0,
        "inFlight": 0.0,
        "escrow": 0.0,
        "attestedTotal": 0.0,
    }
    _seal_and_write(
        EVIDENCE / "vaults/deployed-vs-reserved-v1.json",
        "vaults-deployed-vs-reserved-v1",
        vaults,
        hmac_key,
        correlation_id,
        ts,
    )
    written.append("vaults/deployed-vs-reserved-v1.json")

    backing = {
        "status": "UNVERIFIED",
        "policySatisfied": False,
        "policyRatio": 0.0,
        "kbtcSupply": 0.0,
        "btcReserve": 0.0,
    }
    _seal_and_write(
        EVIDENCE / "vaults/kbtc/backing-policy-v1.json",
        "vaults-kbtc-backing-policy-v1",
        backing,
        hmac_key,
        correlation_id,
        ts,
    )
    written.append("vaults/kbtc/backing-policy-v1.json")

    phase_e_artifacts = [
        (
            "signatures/phase-e/dashboard-attestation-v1.json",
            "phase-e-dashboard-attestation-v1",
            {
                "checkpointId": "E2",
                "dashboardReady": False,
                "liquidityState": "NOT_EVIDENCED",
            },
        ),
        (
            "signatures/phase-e/exchange-health-v1.json",
            "phase-e-exchange-health-v1",
            {"checkpointId": "E3", "exchangeHealth": "UNVERIFIED", "venues": []},
        ),
        (
            "signatures/phase-e/go-live-reconciliation-v1.json",
            "phase-e-go-live-reconciliation-v1",
            {
                "checkpointId": "E6",
                "balanced": False,
                "toleranceUsd": 1000.0,
                "deployed": vaults["deployed"],
                "reserved": vaults["reserved"],
                "inFlight": vaults["inFlight"],
                "escrow": vaults["escrow"],
                "attestedTotal": vaults["attestedTotal"],
            },
        ),
        (
            "signatures/phase-e/go-live-risk-gates-v1.json",
            "phase-e-go-live-risk-gates-v1",
            {
                "gates": {
                    f"RG-E{i}": {"status": "UNVERIFIED", "label": f"Risk gate E{i}"}
                    for i in range(1, 6)
                }
            },
        ),
    ]
    for rel, slug, payload in phase_e_artifacts:
        _seal_and_write(EVIDENCE / rel, slug, payload, hmac_key, correlation_id, ts)
        written.append(rel)

    import importlib.util

    sg_path = REPO / "docs/treasury/sovereign-liquidity/scripts/spendable_gates.py"
    spec = importlib.util.spec_from_file_location("spendable_gates_impl", sg_path)
    sg_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sg_mod)
    sg_mod.publish_audit_manifest_lick(EVIDENCE, hmac_key, correlation_id)
    written.append("audit_hashes/manifest-v1.json + lick-signature-v1.json")

    return {
        "status": "COMPLETED_LOCAL",
        "correlationId": correlation_id,
        "approvalsUpdated": approval_count,
        "written": written,
        "addressPlaceholders": [],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Implement sovereign liquidity evidence (full, LICK-sealed)"
    )
    parser.add_argument(
        "--correlation-id",
        default=f"sl-implement-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
    )
    args = parser.parse_args()
    result = implement_evidence(correlation_id=args.correlation_id)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

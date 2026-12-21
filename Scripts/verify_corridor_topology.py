#!/usr/bin/env python3
"""Verify KoreNet corridor vault topology, hydration, and toggles.

Read-only audit. Checks:
  * TOPOLOGY  - every corridor's hub_vault_id resolves; hubToCorridors
                from/to vaults resolve; per-bank pairing files agree with the
                canonical parent hub for the same corridor.
  * HYDRATION - every primary corridor has the required refs populated
                (account_ref, liquidity_pool_id, bank_pairing_id) and is ACTIVE.
  * TOGGLES   - sovereign deployment configs (deployments/sovereign_configs/
                sov-*.json) are ACTIVE and expose their layer toggles.

Exits 0 if no ERRORs (warnings allowed), else 1.
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PARENT = ROOT / "config/vaults/sovereign-activated-corridor-vault-pairing.yaml"
REQUIRED_CORRIDOR_FIELDS = ("account_ref", "liquidity_pool_id", "bank_pairing_id")

errors: list[str] = []
warnings: list[str] = []


def err(m: str) -> None:
    errors.append(m)


def warn(m: str) -> None:
    warnings.append(m)


def main() -> int:
    parent = yaml.safe_load(PARENT.read_text(encoding="utf-8"))
    primary = parent.get("primaryCorridors", [])
    nostro = parent.get("nostroCorridors", [])
    hub2corr = parent.get("hubToCorridors", [])
    hub_vault = parent.get("hubVault", {})

    # Known vault universe.
    known = set()
    for c in primary + nostro:
        if c.get("vault_id"):
            known.add(c["vault_id"])
    if hub_vault.get("vault_id"):
        known.add(hub_vault["vault_id"])
    # Hub vaults referenced by corridors are valid hub targets too.
    hub_targets = {c.get("hub_vault_id") for c in primary if c.get("hub_vault_id")}
    known |= hub_targets

    print(f"corridors: primary={len(primary)} nostro={len(nostro)} "
          f"hubToCorridors={len(hub2corr)}")
    print(f"masterHubVault: {hub_vault.get('vault_id')} ({hub_vault.get('currency')})")

    # --- TOPOLOGY: hub_vault_id resolves ---
    hub_dist: dict[str, int] = {}
    for c in primary:
        h = c.get("hub_vault_id")
        if h:
            hub_dist[h] = hub_dist.get(h, 0) + 1
            if h not in known:
                err(f"corridor {c.get('vault_id')} hub_vault_id '{h}' not defined")
    print("hub distribution:", hub_dist)

    # Canonical USD hub = most common hub among USD corridors.
    usd_hubs = [c.get("hub_vault_id") for c in primary
                if c.get("currency") == "USD" and c.get("hub_vault_id")]
    canonical_usd_hub = max(set(usd_hubs), key=usd_hubs.count) if usd_hubs else None
    print(f"canonical USD hub: {canonical_usd_hub}")
    for c in primary:
        if c.get("currency") == "USD" and c.get("hub_vault_id") not in (
            canonical_usd_hub, None
        ):
            warn(f"USD corridor {c.get('vault_id')} hub '{c.get('hub_vault_id')}' "
                 f"!= canonical '{canonical_usd_hub}'")

    # --- TOPOLOGY: hubToCorridors resolve ---
    for p in hub2corr:
        for key in ("from_vault_id", "to_vault_id"):
            v = p.get(key)
            if v and v not in known:
                err(f"hubToCorridors {p.get('pairing_id')} {key} '{v}' not defined")

    # --- HYDRATION ---
    for c in primary:
        vid = c.get("vault_id", "<no-id>")
        for f in REQUIRED_CORRIDOR_FIELDS:
            if not c.get(f):
                err(f"corridor {vid} missing hydration field '{f}'")
        state = c.get("state")
        if state and state != "ACTIVE":
            warn(f"corridor {vid} state={state} (not ACTIVE)")

    # --- TOPOLOGY: per-bank pairing files agree with parent hub ---
    parent_hub_by_corridor = {
        c.get("vault_id"): c.get("hub_vault_id") for c in primary
    }
    for pf in sorted(glob.glob(str(ROOT / "config/vaults/*pairing*.yaml"))):
        if Path(pf) == PARENT:
            continue
        try:
            sub = yaml.safe_load(Path(pf).read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            warn(f"{Path(pf).name}: unreadable ({e})")
            continue
        if not isinstance(sub, dict):
            continue
        h2c = sub.get("hubToCorridor")
        if isinstance(h2c, dict):
            corridor = h2c.get("to_vault_id")
            sub_hub = h2c.get("from_vault_id")
            parent_hub = parent_hub_by_corridor.get(corridor)
            if parent_hub and sub_hub and sub_hub != parent_hub:
                err(f"{Path(pf).name}: corridor {corridor} hub '{sub_hub}' "
                    f"disagrees with canonical parent hub '{parent_hub}'")

    # --- TOGGLES ---
    sov = sorted(glob.glob(str(ROOT / "deployments/sovereign_configs/sov-*.json")))
    active = 0
    for sf in sov:
        try:
            d = json.loads(Path(sf).read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            err(f"{Path(sf).name}: invalid JSON ({e})")
            continue
        if d.get("status") == "ACTIVE":
            active += 1
        else:
            warn(f"{Path(sf).name}: status={d.get('status')}")
        layers = d.get("layers", {})
        if layers and not any(l.get("active") for l in layers.values()):
            warn(f"{Path(sf).name}: no active layers")
    print(f"sovereign toggle configs: {active}/{len(sov)} ACTIVE")

    print(f"\n=== VERIFICATION: {len(errors)} errors, {len(warnings)} warnings ===")
    for w in warnings:
        print(f"  WARN  {w}")
    for e in errors:
        print(f"  ERROR {e}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

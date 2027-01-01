#!/usr/bin/env python3
"""Check declared portal rollout coverage. Does not probe or modify production."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "services/shared/omega_supreme_estate.v1.json"
EXPECTED = {
    "command-center","control-center","treasury-hub","payments-hub","card-portal",
    "kcm1","kcm2","tier-one","koretradex","one-korenet","omega-portal",
    "quantum-v13","approved-payments","crm","business-suite","ncd",
}

def validate(root=ROOT):
    data=json.loads((root / "services/shared/omega_supreme_estate.v1.json").read_text(encoding="utf-8"))
    marker=data["profileId"]
    portals=data["portalSurfaces"]
    ids=[p["id"] for p in portals]
    assert set(ids)==EXPECTED and len(ids)==len(EXPECTED)
    assert len(set(data["standards"]))==5 and "OmniFinal" in data["standards"]
    assert len(set(data["modes"]))==8
    for portal in portals:
        assert portal["runtimeState"]=="NOT_VERIFIED"
        for rel in portal["adapters"]:
            content=(root / rel).read_text(encoding="utf-8")
            assert marker in content or "SovereignTierBadge" in content or "estate_profile_projection" in content, rel
    for row in data["sharedUxConsumers"]:
        assert row["runtimeState"]=="NOT_VERIFIED"
        assert "register_ux(" in (root / row["source"]).read_text(encoding="utf-8")
        assert marker in (root / row["adapter"]).read_text(encoding="utf-8")
    families=data["estateFamilies"]
    assert len({f["id"] for f in families})==len(families)
    assert all(f["inventoryState"]=="ENUMERATION_REQUIRED" and f["runtimeState"]=="NOT_VERIFIED" for f in families)
    assert data["editionOverlays"] == ["Infinity Prime+++", "Eternal Supreme Celestial Quantum Transcendental"]
    assert {a["name"] for a in data["assuranceTargets"]} == {"GAPA","KIP","PCI DSS","ISO 27001","MQSGA","Full Sovereign Certified"}
    assert all(a["state"] == "NOT_ASSESSED" for a in data["assuranceTargets"])
    assert data["training"]["target"] == "GT-0"
    assert data["training"]["authorizationState"] == "GATED_LIVE_NOT_SUBMITTED"
    assert data["training"]["allAgentsCertified"] is False
    assert not data["executionPolicy"]["profileGrantsPermission"]
    assert not data["executionPolicy"]["financialExecution"]
    assert not data["executionPolicy"]["forcedSettlementBypass"]
    return {"named_portals":len(portals),"shared_ux_consumers":len(data["sharedUxConsumers"]),"families_requiring_enumeration":len(families),"runtime_verified":0}

if __name__=="__main__":
    print(json.dumps(validate(),sort_keys=True))

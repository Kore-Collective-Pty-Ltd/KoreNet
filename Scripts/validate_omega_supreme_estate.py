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
    "vip-portal","microsoft-365","customer-portal","tenant-portal",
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
    combined = json.loads((root / "services/shared/omega7777_profiles.v1.json").read_text(encoding="utf-8"))
    assert combined["base"]["id"] == "OMEGA7777"
    assert combined["expanded"]["id"] == "ACTIONS777"
    assert combined["expanded"]["inherits"] == combined["base"]["id"]
    assert {f["id"] for f in families} == {f["id"] for f in combined["base"]["estateFamilies"]}
    assert {p["id"] for p in portals} == {p["id"] for p in combined["base"]["portalSurfaces"]}
    members = {m for g in combined["base"]["modifierGroups"] for m in g["members"]}
    assert {"All LICK variants","All UV variants","Quantum Handshake","KoreHQ","QUEST","KorePayX","Ledger Truth","GT-0"} <= members
    assert {"data-plane","fabric-mesh","service-bus","event-grid","redis-cache","event-hub","signalr","logic-apps","azure-functions","triggers","control-planes","master-control-planes","scp","pcf","rails","accounts","korevaults"} <= {f["id"] for f in families}
    assert all(t["state"] == "NOT_VERIFIED" for t in combined["expanded"]["targets"])
    assert {"upstream", "downstream", "fibre"} <= {t["id"] for t in combined["expanded"]["targets"]}
    groups = combined["base"]["groups"]
    assert {g["id"] for g in groups} == {"SKILLS777", "TIERS777"}
    grouped = [member for group in groups for member in group["members"]]
    assert set(grouped) == members and len(grouped) == len(members)
    assert combined["base"]["inventoryPolicy"]["completeness"] == "ENUMERATION_REQUIRED"
    for rel in ("korenet_portal/app/omega7777-profile.json", "services/customer-portal/omega7777-profile.json"):
        assert json.loads((root / rel).read_text(encoding="utf-8")) == combined
    frontend = (root / "frontend/src/omega7777-profile.ts").read_text(encoding="utf-8")
    assert json.loads(frontend.removeprefix("export default ").removesuffix(";\n")) == combined
    tenant = (root / "korenet_portal/app/main.py").read_text(encoding="utf-8")
    assert 'request.session.get("auth_method") != "m365"' in tenant
    customer = (root / "services/customer-portal/app.py").read_text(encoding="utf-8")
    assert 'register_auth(app, service_name="KoreNet Customer Portal"' in customer
    assert "generate_portal_token" not in customer and "verify_aud" not in customer
    assert all(combined["policy"][key] is False for key in ("grantsAuthorization","certifies","executesFinancialOperations","startsGT0","claimsLegalSovereignty","claimsDeployment"))
    return {"combined_profile":combined["base"]["id"],"expanded_profile":combined["expanded"]["id"],"modifier_count":len(members),"expansion_targets":len(combined["expanded"]["targets"]),"named_portals":len(portals),"shared_ux_consumers":len(data["sharedUxConsumers"]),"families_requiring_enumeration":len(families),"runtime_verified":0}

def validate_rollout_scope():
    import sys
    sys.path.insert(0,str(ROOT / "services/shared"))
    from omega_supreme_portal_profile import resolve_rollout_scope, entitlement_acceptance_requirements, estate_profile_projection
    estate = resolve_rollout_scope("Actions777", {"kind":"ESTATE"})
    for identifier in ("Skills777", "Tiers777"):
        group = resolve_rollout_scope(identifier, {"kind": "ITEM", "id": "tenant-portal"})
        assert group["profile"] == identifier.upper() and group["executionAuthorized"] is False
    assert estate["executionAuthorized"] is False
    assert len(estate["targets"]) == 98
    assert len({target["id"] for target in estate["targets"]}) == len(estate["targets"])
    assert all(target["state"] == "ENUMERATION_AND_EVIDENCE_REQUIRED" for target in estate["targets"])
    item = resolve_rollout_scope("Actions777", {"kind":"ITEM", "id":"treasury-hub"})
    assert [target["id"] for target in item["targets"]] == ["treasury-hub"]
    for target_id in ("vip-portal", "microsoft-365", "customer-portal", "tenant-portal", "upstream", "downstream", "fibre"):
        item = resolve_rollout_scope("Actions777", {"kind": "ITEM", "id": target_id})
        assert [target["id"] for target in item["targets"]] == [target_id]
    for scope in (None, {}, {"kind":"ITEM","id":"unknown"}):
        try:
            resolve_rollout_scope("Actions777",scope)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid or missing rollout scope accepted")
    requirements = entitlement_acceptance_requirements()
    assert requirements["defaultDeny"] and requirements["automaticGrant"] is False
    assert requirements["executionAuthorized"] is False
    assert estate_profile_projection()["entitlementAcceptance"] == requirements
    return {"explicit_estate_entries":len(estate["targets"]), "single_item_scope_verified":True, "execution_authorized":False}

if __name__=="__main__":
    print(json.dumps({**validate(),**validate_rollout_scope()},sort_keys=True))

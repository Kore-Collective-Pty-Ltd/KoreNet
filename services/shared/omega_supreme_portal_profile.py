"""Read-only Omega Supreme estate target profile. Design scope is not runtime proof."""
import json
from pathlib import Path

PROFILE_PATH = Path(__file__).with_name("omega_supreme_estate.v1.json")
COMBINED_PROFILE_PATH = Path(__file__).with_name("omega7777_profiles.v1.json")
TRANSACTION_CATALOGUE_PATH = Path(__file__).with_name("payment_routing777_catalogue.v1.json")


def load_combined_profiles():
    data = json.loads(COMBINED_PROFILE_PATH.read_text(encoding="utf-8"))
    if (data.get("schema") != "korenet.omega7777-combined-profiles/v1"
            or data["base"]["id"] != "OMEGA7777"
            or data["expanded"]["id"] != "ACTIONS777"
            or data["expanded"]["inherits"] != data["base"]["id"]
            or any(data["policy"][key] is not False for key in ("grantsAuthorization", "certifies", "executesFinancialOperations", "startsGT0", "claimsLegalSovereignty", "claimsDeployment"))):
        raise ValueError("Invalid combined profile contract")
    return data


def transaction_catalogue_projection():
    try:
        data = json.loads(TRANSACTION_CATALOGUE_PATH.read_text(encoding="utf-8"))
        if data.get("schema") != "korenet.payment-routing777/v1" or data["policy"]["defaultDeny"] is not True:
            raise ValueError("Invalid routing catalogue")
        return data
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "UNAVAILABLE", "groups": []}


def resolve_combined_profile(identifier):
    """Resolve descriptive target metadata only; never activate a modifier."""
    data = load_combined_profiles()
    if not isinstance(identifier, str):
        raise ValueError("Unknown combined profile identifier")
    normalized = identifier.strip().casefold()
    for entry in (data["base"], data["expanded"], *data["base"]["groups"], *transaction_catalogue_projection()["groups"]):
        if normalized in {entry["id"].casefold(), entry.get("displayName", entry.get("name", "")).casefold(), *(alias.casefold() for alias in entry.get("aliases", []))}:
            return {"selected": {**entry, "status": entry.get("status", "DESIGN_SCOPE_ONLY")}, "base": data["base"], "policy": data["policy"]}
    raise ValueError("Unknown combined profile identifier")

def load_estate_profile():
    data = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    if data.get("schema") != "korenet.omega-supreme-estate/v1":
        raise ValueError("Invalid estate profile schema")
    return data

def estate_profile_projection():
    try:
        data = load_estate_profile()
        return {
            "status": "DESIGN_SCOPE_ONLY",
            "profileId": data["profileId"],
            "combinedProfiles": load_combined_profiles(),
            "transactionCatalogue777": transaction_catalogue_projection(),
            "standards": data["standards"],
            "modes": data["modes"],
            "editionOverlays": data["editionOverlays"],
            "assuranceTargets": data["assuranceTargets"],
            "training": data["training"],
            "portalSurfaces": data["portalSurfaces"],
            "estateFamilies": data["estateFamilies"],
            "requiredEvidence": data["requiredEvidence"],
            "executionPolicy": data["executionPolicy"],
            "entitlementAcceptance": entitlement_acceptance_requirements(),
            "rolloutScope": "EXPLICIT_ITEM_OR_ESTATE_REQUIRED",
        }
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "UNAVAILABLE", "runtimeState": "NOT_VERIFIED"}


def resolve_rollout_scope(identifier, scope):
    """Prepare a target list, never an entitlement grant, mission or rollout."""
    profile = resolve_combined_profile(identifier)
    if not isinstance(scope, dict) or scope.get("kind") not in {"ITEM", "ESTATE"}:
        raise ValueError("Explicit rollout scope required")
    base = profile["base"]
    entries = base["estateFamilies"] + base["portalSurfaces"]
    if scope["kind"] == "ITEM":
        entries = [item for item in entries if item["id"] == scope.get("id")]
        if len(entries) != 1:
            raise ValueError("Unknown or ambiguous rollout target")
    return {
        "profile": profile["selected"]["id"],
        "kind": scope["kind"],
        "targets": [
            {"id": item["id"], "name": item["name"],
             "state": "ENUMERATION_AND_EVIDENCE_REQUIRED"} for item in entries
        ],
        "executionAuthorized": False,
    }


def entitlement_acceptance_requirements():
    """Independent acceptance gates; not the user's live entitlements."""
    return {
        "classification": "REQUIREMENTS_ONLY",
        "delegatedScope": "KoreNet.Execute",
        "resourceRole": "KoreNet.Bob.Execute",
        "requirements": [
            "verified tenant and operator identity",
            "authorized explicit delegated scope and resource role assignment",
            "resource and operation-specific entitlement",
            "dedicated execution mTLS binding and executable runbook registry",
            "signed exact-payload approval and PNR preflight",
            "independent release, rollback and authenticated outcome evidence",
        ],
        "defaultDeny": True,
        "automaticGrant": False,
        "financialExecutionThroughPortal": False,
        "executionAuthorized": False,
    }

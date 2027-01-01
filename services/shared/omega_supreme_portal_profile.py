"""Read-only Omega Supreme estate target profile. Design scope is not runtime proof."""
import json
from pathlib import Path

PROFILE_PATH = Path(__file__).with_name("omega_supreme_estate.v1.json")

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
            "standards": data["standards"],
            "modes": data["modes"],
            "editionOverlays": data["editionOverlays"],
            "assuranceTargets": data["assuranceTargets"],
            "training": data["training"],
            "portalSurfaces": data["portalSurfaces"],
            "estateFamilies": data["estateFamilies"],
            "requiredEvidence": data["requiredEvidence"],
            "executionPolicy": data["executionPolicy"],
        }
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "UNAVAILABLE", "runtimeState": "NOT_VERIFIED"}

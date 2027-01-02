"""Immutable, read-only Omega7777 / Actions777 presentation."""
import json
from pathlib import Path

PROFILE = Path(__file__).with_name("omega7777-profile.json")


def profile_for(surface_id):
    data = json.loads(PROFILE.read_text(encoding="utf-8"))
    if (
        data["base"]["id"] != "OMEGA7777"
        or data["expanded"]["id"] != "ACTIONS777"
        or data["expanded"]["inherits"] != data["base"]["id"]
        or any(data["policy"][key] is not False for key in (
            "grantsAuthorization", "certifies", "executesFinancialOperations",
            "startsGT0", "claimsLegalSovereignty", "claimsDeployment",
        ))
        or any(target["state"] != "NOT_VERIFIED" for target in data["expanded"]["targets"])
        or surface_id not in {surface["id"] for surface in data["base"]["portalSurfaces"]}
    ):
        raise ValueError("Invalid target profile")
    return {
        "surface": surface_id,
        "base": data["base"],
        "expanded": data["expanded"],
        "policy": data["policy"],
        "status": "DESIGN_SCOPE_ONLY",
        "runtimeState": "NOT_VERIFIED",
    }

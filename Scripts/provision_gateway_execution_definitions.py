#!/usr/bin/env python3
"""Attended Entra admin helper. Plans or provisions definitions only; grants nothing."""
import argparse
import hashlib
import json
import subprocess
import sys
from copy import deepcopy
from uuid import NAMESPACE_URL, UUID, uuid5

TENANT = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
APP = "b145aae8-d696-45db-b2f3-edb06cf75c32"
BASE = "https://graph.microsoft.com/v1.0/applications"
SCOPE = "KoreNet.Execute"
ROLE = "KoreNet.Bob.Execute"
CONFIRM = "CONFIRM ENTRA EXECUTION DEFINITION PROVISIONING"
SCOPE_ID = str(uuid5(NAMESPACE_URL, APP + "/" + SCOPE))
ROLE_ID = str(uuid5(NAMESPACE_URL, APP + "/" + ROLE))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def az(args):
    # No token or credential is accepted by this helper. Azure CLI uses the
    # independently signed-in administrator's delegated session.
    p = subprocess.run(["az", *args, "--only-show-errors", "-o", "json"],
                       check=False, capture_output=True, text=True, timeout=90)
    if p.returncode:
        raise RuntimeError("Azure CLI operation failed; reconcile before retry")
    return json.loads(p.stdout) if p.stdout.strip() else None


def metadata():
    account = az(["account", "show"])
    if account.get("tenantId") != TENANT or account.get("user", {}).get("type") != "user":
        raise RuntimeError("Attended canonical tenant administrator session required")
    app = az(["rest", "--method", "get", "--url",
              BASE + "(appId='" + APP + "')?$select=id,appId,api,appRoles,signInAudience"])
    if app.get("appId") != APP or app.get("signInAudience") != "AzureADMyOrg":
        raise RuntimeError("Unexpected app registration identity or audience")
    if str(UUID(app["id"])) != app["id"]:
        raise RuntimeError("Invalid application object ID")
    return app


def plan(app):
    if app["appId"] != APP or app["signInAudience"] != "AzureADMyOrg":
        raise ValueError("Unexpected resource app")
    api = deepcopy(app["api"])
    roles = deepcopy(app["appRoles"])
    if not isinstance(api, dict) or not isinstance(roles, list):
        raise ValueError("Incomplete resource metadata")
    scopes = api.get("oauth2PermissionScopes")
    if not isinstance(scopes, list):
        raise ValueError("Incomplete delegated scope metadata")
    # Preserve every existing permission definition; don't replace, enable,
    # disable, rename or delete any old definition, including disabled entries.
    old = {s.get("value") for s in scopes}
    if not {"KoreNet.Read", "KoreNet.Write"} <= old:
        raise ValueError("Existing Read/Write definitions must be present")
    new_scope = {"id": SCOPE_ID, "value": SCOPE, "type": "Admin", "isEnabled": True,
                 "adminConsentDisplayName": "Request governed KoreNet operational execution",
                 "adminConsentDescription": "Exact independently authorized non-financial operations only.",
                 "userConsentDisplayName": None, "userConsentDescription": None}
    new_role = {"id": ROLE_ID, "value": ROLE, "allowedMemberTypes": ["Application"],
                "isEnabled": True, "displayName": "KoreNet delegated gateway execution workload",
                "description": "Dedicated gateway to Bob execution adapter only."}
    def add_exact(collection, desired, required):
        matches = [i for i in collection if i.get("value") == desired["value"] or i.get("id") == desired["id"]]
        if matches:
            if len(matches) != 1 or any(matches[0].get(k) != desired[k] for k in required):
                raise ValueError("Existing execution definition differs; administrator reconciliation required")
            return False
        collection.append(desired)
        return True

    scope_change = add_exact(scopes, new_scope, ("id", "value", "type", "isEnabled"))
    role_change = add_exact(roles, new_role, ("id", "value", "allowedMemberTypes", "isEnabled"))
    # Graph appRole origin is server-generated and is not a writable field.
    roles = [{k: v for k, v in entry.items() if k != "origin"} for entry in roles]
    patch = {}
    if scope_change:
        patch["api"] = api
    if role_change:
        patch["appRoles"] = roles
    return {"tenantId": TENANT, "appId": APP, "objectId": app["id"],
            "preimageSha256": digest(app), "patchSha256": digest(patch),
            "scopeDefinitionId": SCOPE_ID, "roleDefinitionId": ROLE_ID,
            "patch": patch, "grantAttempted": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--expected-preimage-sha256")
    parser.add_argument("--expected-patch-sha256")
    parser.add_argument("--confirm")
    options = parser.parse_args()
    app = metadata()
    change = plan(app)
    # Output only public definition IDs and digest, not credentials or raw
    # tenant-wide object exports. Definition contents are in the source.
    report = {k: v for k, v in change.items() if k != "patch"}
    report["definitionChangesPending"] = sorted(change["patch"])
    if not options.apply:
        print(json.dumps({**report, "status": "PLAN_ONLY"}, indent=2))
        return
    if (options.confirm != CONFIRM or options.expected_preimage_sha256 != change["preimageSha256"]
            or options.expected_patch_sha256 != change["patchSha256"]):
        raise RuntimeError("Exact reviewed definition plan and confirmation required")
    if change["patch"]:
        # Serialize administrative changes externally; the metadata digest is
        # rechecked immediately before PATCH but is not a distributed lock.
        if digest(metadata()) != change["preimageSha256"]:
            raise RuntimeError("Concurrent resource change detected")
        az(["rest", "--method", "patch", "--url", BASE + "/" + change["objectId"],
            "--headers", "Content-Type=application/json", "--body", json.dumps(change["patch"])])
    observed = metadata()
    if plan(observed)["patch"]:
        raise RuntimeError("Definition readback incomplete; reconcile without blind retry")
    # Verify all pre-existing definitions still present, not only the new ones.
    for before, after in [(app["api"]["oauth2PermissionScopes"], observed["api"]["oauth2PermissionScopes"]),
                          (app["appRoles"], observed["appRoles"])]:
        for old in before:
            if not any(all(row.get(k) == v for k, v in old.items() if k != "origin") for row in after):
                raise RuntimeError("Existing definition drift detected; independent admin review required")
    print(json.dumps({**report, "status": "DEFINITIONS_VERIFIED",
                      "consentGranted": False, "appRoleAssigned": False, "executionEnabled": False}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"status": "BLOCKED_OR_UNKNOWN", "message": str(error)}), file=sys.stderr)
        sys.exit(1)

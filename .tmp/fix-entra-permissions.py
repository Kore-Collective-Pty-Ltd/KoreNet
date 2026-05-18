#!/usr/bin/env python3
"""Query and fix KoreNet Teams Integration Graph permissions."""
import json
import subprocess
import sys

APP_ID = "ec240c51-f030-4c33-8691-55d7a9dffb0b"
GRAPH_SP = "00000003-0000-0000-c000-000000000000"

# Target permissions from fleet readiness audit
TARGET_APP_ROLES = {
    "Channel.ReadBasic.All",
    "Team.ReadBasic.All",
    "TeamMember.Read.All",
    "User.Read.All",
    "Group.Read.All",
    "GroupMember.Read.All",
    "Mail.Send",
    "TeamsAppInstallation.ReadWriteForTeam.All",
    "TeamsAppInstallation.ReadWriteSelfForTeam.All",
}

# ChannelMessage.Send is delegated-only (no application app role in Graph).
TARGET_DELEGATED = {
    "Chat.ReadWrite",
    "ChannelMessage.Send",
    "TeamsAppInstallation.ReadWriteForTeam",
    "TeamsAppInstallation.ReadWriteSelfForTeam",
}

# Over-privileged vs minimal fleet comms posture (remove if present)
REMOVE_APP_ROLES = {
    "Files.ReadWrite.All",
    "Calendars.ReadWrite",
}


AZ = r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"


def az(*args):
    r = subprocess.run([AZ, *args], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr or r.stdout, file=sys.stderr)
        sys.exit(r.returncode)
    return r.stdout.strip() if r.stdout else ""


def graph_get(path: str):
    uri = f"https://graph.microsoft.com/v1.0{path}"
    return json.loads(az("rest", "--method", "GET", "--uri", uri))


def main():
    graph = graph_get(
        f"/servicePrincipals?$filter=appId eq '{GRAPH_SP}'&$select=appRoles,oauth2PermissionScopes"
    )["value"][0]

    role_by_name = {r["value"]: r["id"] for r in graph["appRoles"] if r.get("isEnabled")}
    scope_by_name = {s["value"]: s["id"] for s in graph["oauth2PermissionScopes"]}

    print("=== Graph permission IDs ===")
    for name in sorted(TARGET_APP_ROLES | TARGET_DELEGATED):
        if name in role_by_name:
            print(f"  APP  {name}: {role_by_name[name]}")
        elif name in scope_by_name:
            print(f"  SCOPE {name}: {scope_by_name[name]}")
        else:
            print(f"  MISSING {name}")

    # Current app registration permissions
    current = json.loads(az("ad", "app", "permission", "list", "--id", APP_ID))
    current_role_ids = set()
    current_scope_ids = set()
    for block in current:
        if block.get("resourceAppId") == GRAPH_SP:
            for ra in block.get("resourceAccess", []):
                if ra["type"] == "Role":
                    current_role_ids.add(ra["id"])
                else:
                    current_scope_ids.add(ra["id"])

    id_to_role = {v: k for k, v in role_by_name.items()}
    id_to_scope = {v: k for k, v in scope_by_name.items()}

    print("\n=== Currently declared on app ===")
    for rid in sorted(current_role_ids):
        print(f"  APP  {id_to_role.get(rid, rid)}")
    for sid in sorted(current_scope_ids):
        print(f"  SCOPE {id_to_scope.get(sid, sid)}")

    # Build desired resourceAccess
    desired_roles = []
    for name in TARGET_APP_ROLES:
        if name not in role_by_name:
            print(f"WARN: app role not found: {name}", file=sys.stderr)
            continue
        desired_roles.append({"id": role_by_name[name], "type": "Role"})

    desired_scopes = []
    for name in TARGET_DELEGATED:
        if name not in scope_by_name:
            print(f"WARN: delegated scope not found: {name}", file=sys.stderr)
            continue
        desired_scopes.append({"id": scope_by_name[name], "type": "Scope"})

    resource_access = desired_roles + desired_scopes

    # Patch app requiredResourceAccess via Microsoft Graph (full replace for Graph API block)
    app_obj = graph_get(f"/applications?$filter=appId eq '{APP_ID}'&$select=id,requiredResourceAccess")
    app = app_obj["value"][0]
    object_id = app["id"]

    rra = app.get("requiredResourceAccess", [])
    graph_block = next((b for b in rra if b["resourceAppId"] == GRAPH_SP), None)
    if graph_block:
        rra = [b for b in rra if b["resourceAppId"] != GRAPH_SP]
    rra.append({"resourceAppId": GRAPH_SP, "resourceAccess": resource_access})

    patch_body = {"requiredResourceAccess": rra}
    patch_uri = f"https://graph.microsoft.com/v1.0/applications/{object_id}"
    subprocess.run(
        [
            AZ, "rest", "--method", "PATCH", "--uri", patch_uri,
            "--headers", "Content-Type=application/json",
            "--body", json.dumps(patch_body),
        ],
        check=True,
    )
    print("\n=== Patched requiredResourceAccess on application ===")

    # Admin consent for application permissions
    print("=== Granting admin consent ===")
    az("ad", "app", "permission", "admin-consent", "--id", APP_ID)

    # Verify consented app roles
    sp = graph_get(
        f"/servicePrincipals?$filter=appId eq '{APP_ID}'&$select=id"
    )["value"][0]
    assignments = graph_get(f"/servicePrincipals/{sp['id']}/appRoleAssignments")["value"]
    print("\n=== Admin-consented application roles ===")
    for a in assignments:
        rid = a.get("appRoleId")
        print(f"  {id_to_role.get(rid, rid)}")

    print("\nDone.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Remove stale/dangerous Graph app role consents and re-grant correct set."""
import json
import subprocess
import sys

AZ = "az"
APP_ID = "ec240c51-f030-4c33-8691-55d7a9dffb0b"
GRAPH = "00000003-0000-0000-c000-000000000000"

# Must NOT remain admin-consented (privilege escalation / not declared)
REVOKE_ROLE_NAMES = {
    "Application.ReadWrite.All",
    "Chat.ReadWrite.All",
    "Mail.Send",
    "Files.ReadWrite.All",
    "Calendars.ReadWrite",
    "Directory.ReadWrite.All",
}


def az(*args):
    r = subprocess.run([AZ, *args], capture_output=True, text=True, shell=True)
    if r.returncode != 0:
        print(r.stderr or r.stdout, file=sys.stderr)
        sys.exit(r.returncode)
    return r.stdout.strip() if r.stdout else ""


def graph(method, path, body=None):
    args = [AZ, "rest", "--method", method, "--uri", f"https://graph.microsoft.com/v1.0{path}"]
    if body is not None:
        args += ["--headers", "Content-Type=application/json", "--body", json.dumps(body)]
    return json.loads(az(*args))


def main():
    graph_sp = graph("GET", f"/servicePrincipals?$filter=appId eq '{GRAPH}'&$select=appRoles")["value"][0]
    role_name_to_id = {r["value"]: r["id"] for r in graph_sp["appRoles"]}
    revoke_ids = {role_name_to_id[n] for n in REVOKE_ROLE_NAMES if n in role_name_to_id}

    sp = graph("GET", f"/servicePrincipals?$filter=appId eq '{APP_ID}'&$select=id")["value"][0]
    sp_id = sp["id"]

    assignments = graph("GET", f"/servicePrincipals/{sp_id}/appRoleAssignments")["value"]
    id_to_name = {v: k for k, v in role_name_to_id.items()}

    print("=== Revoking stale app role assignments ===")
    for a in assignments:
        rid = a["appRoleId"]
        name = id_to_name.get(rid, rid)
        if rid in revoke_ids:
            aid = a["id"]
            graph("DELETE", f"/servicePrincipals/{sp_id}/appRoleAssignments/{aid}")
            print(f"  REVOKED {name} ({aid})")
        else:
            print(f"  kept {name}")

    print("\n=== Re-granting admin consent for declared app roles ===")
    az("ad", "app", "permission", "admin-consent", "--id", APP_ID)

    assignments = graph("GET", f"/servicePrincipals/{sp_id}/appRoleAssignments")["value"]
    print("\n=== Final admin-consented application roles ===")
    for a in assignments:
        rid = a["appRoleId"]
        print(f"  {id_to_name.get(rid, rid)}")

    perms = json.loads(az("ad", "app", "permission", "list", "--id", APP_ID))
    print("\n=== Final declared permissions ===")
    lookup = role_name_to_id.copy()
    scopes = graph("GET", f"/servicePrincipals?$filter=appId eq '{GRAPH}'&$select=oauth2PermissionScopes")["value"][0]
    for s in scopes["oauth2PermissionScopes"]:
        lookup[s["id"]] = s["value"]
    for ra in perms[0]["resourceAccess"]:
        print(f"  {ra['type']} {lookup.get(ra['id'], ra['id'])}")

    print("\nDone.")


if __name__ == "__main__":
    main()

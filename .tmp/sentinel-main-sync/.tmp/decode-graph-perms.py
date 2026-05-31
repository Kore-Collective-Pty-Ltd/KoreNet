#!/usr/bin/env python3
import json, subprocess
AZ = r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
GRAPH = "00000003-0000-0000-c000-000000000000"
APP = "ec240c51-f030-4c33-8691-55d7a9dffb0b"

def az(*a):
    return subprocess.run([AZ, *a], capture_output=True, text=True, check=True).stdout

uri = f"https://graph.microsoft.com/v1.0/servicePrincipals?$filter=appId eq '{GRAPH}'&$select=appRoles,oauth2PermissionScopes"
g = json.loads(az("rest", "--method", "GET", "--uri", uri))["value"][0]
lookup = {r["id"]: ("APP", r["value"]) for r in g["appRoles"]}
lookup.update({s["id"]: ("SCOPE", s["value"]) for s in g["oauth2PermissionScopes"]})

perms = json.loads(az("ad", "app", "permission", "list", "--id", APP))
print("=== Declared on app registration ===")
for ra in perms[0]["resourceAccess"]:
    t, n = lookup.get(ra["id"], ("?", ra["id"]))
    print(f"  {t} {n}")

sp = json.loads(az("rest", "--method", "GET", "--uri",
    f"https://graph.microsoft.com/v1.0/servicePrincipals?$filter=appId eq '{APP}'&$select=id"))["value"][0]
assigns = json.loads(az("rest", "--method", "GET", "--uri",
    f"https://graph.microsoft.com/v1.0/servicePrincipals/{sp['id']}/appRoleAssignments"))["value"]
print("\n=== Admin-consented application roles ===")
for a in assigns:
    rid = a["appRoleId"]
    t, n = lookup.get(rid, ("?", rid))
    print(f"  {t} {n}")

# Stale consents not in declaration
declared_roles = {ra["id"] for ra in perms[0]["resourceAccess"] if ra["type"] == "Role"}
consented = {a["appRoleId"] for a in assigns}
stale = consented - declared_roles
missing = declared_roles - consented
print("\n=== Stale consents (remove) ===")
for rid in stale:
    print(f"  {lookup.get(rid, ('?', rid))[1]}")
print("\n=== Missing consent (grant) ===")
for rid in missing:
    print(f"  {lookup.get(rid, ('?', rid))[1]}")

print("\n=== Send-related application roles ===")
for r in g["appRoles"]:
    if "Send" in r["value"] and "Channel" in r["value"]:
        print(f"  {r['value']}: {r['id']}")

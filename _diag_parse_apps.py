import json, os

BASE = r"C:\Code\KoreNetFinal\KoreNet"

# Microsoft Graph resourceAppId
GRAPH_APP_ID = "00000003-0000-0000-c000-000000000000"
# Bot Framework resourceAppId
BOT_FRAMEWORK_APP_ID = "00000009-0000-0000-c000-000000000000"

files = [
    ("_diag_teams_integration_app.json", "KoreNet Teams Integration"),
    ("_diag_copilot_prime_bot.json", "KoreNet Copilot Prime Bot"),
]

for fname, label in files:
    path = os.path.join(BASE, fname)
    if not os.path.exists(path):
        print(f"--- {label}: FILE NOT FOUND ---")
        continue
    d = json.load(open(path, encoding="utf-8"))
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"  AppId: {d.get('appId')}")
    print(f"  ObjectId: {d.get('id')}")
    print(f"  SignInAudience: {d.get('signInAudience')}")
    print(f"  IdentifierUris: {d.get('identifierUris')}")
    print(f"  Web RedirectUris: {d.get('web', {}).get('redirectUris', [])}")
    print(f"  isFallbackPublicClient: {d.get('isFallbackPublicClient')}")
    
    perms = d.get("requiredResourceAccess", [])
    print(f"\n  Required Resource Access ({len(perms)} resources):")
    for r in perms:
        res_id = r["resourceAppId"]
        label_res = "Microsoft Graph" if res_id == GRAPH_APP_ID else ("Bot Framework" if res_id == BOT_FRAMEWORK_APP_ID else res_id)
        print(f"    Resource: {label_res} ({res_id})")
        for p in r.get("resourceAccess", []):
            print(f"      {p['type']:12s} -> {p['id']}")
    
    # Check for bot channel registration info
    if "api" in d:
        print(f"\n  API config:")
        print(f"    oauth2PermissionScopes: {len(d['api'].get('oauth2Permissions', d['api'].get('oauth2PermissionScopes', [])))}")
    
    print(f"{'='*60}")

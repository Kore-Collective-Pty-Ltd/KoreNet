import json
import os
import subprocess

AZ_PY = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\python.exe"
AZ = [AZ_PY, "-IBm", "azure.cli"] if os.path.exists(AZ_PY) else ["az"]
APP = "806affba-91cf-427b-b5bd-2442e24b4961"

r = subprocess.run(AZ + ["rest", "--method", "GET", "--url",
                         f"https://graph.microsoft.com/v1.0/applications(appId='{APP}')",
                         "--only-show-errors"], capture_output=True, text=True)
app = json.loads(r.stdout)
uris = list((app.get("web") or {}).get("redirectUris") or [])

print(f"  app       : {app.get('displayName')}  ({APP})")
print(f"  objectId  : {app.get('id')}")
print(f"  web URIs  : {len(uris)}")

backup = os.path.join(os.environ["TEMP"], "portal_app_redirecturis_backup.json")
json.dump({"appId": APP, "objectId": app.get("id"), "web_redirectUris": uris},
          open(backup, "w"), indent=2)
print(f"  backup    : {backup}")

print("\n  === kcm hosts currently registered ===")
kcm = [u for u in uris if "kcm" in u.lower()]
print("   ", kcm or "NONE")

target = "https://kcm2.korenet.cloud/auth/callback"
print(f"\n  target URI : {target}")
print(f"  present    : {target in uris}")

# does every existing entry follow the /auth/callback convention?
odd = [u for u in uris if not u.endswith("/auth/callback")]
print(f"  entries NOT ending /auth/callback: {len(odd)}")
for u in odd[:8]:
    print("    ", u)

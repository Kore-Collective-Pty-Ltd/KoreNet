import json
import os
import subprocess
import sys

AZ_PY = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\python.exe"
AZ = [AZ_PY, "-IBm", "azure.cli"] if os.path.exists(AZ_PY) else ["az"]
APP = "806affba-91cf-427b-b5bd-2442e24b4961"
OBJ = "96d81e5d-0a57-4d1a-8c57-5e52ae092b04"
TARGET = "https://commandos.korenet.cloud/auth/callback"


def get_app():
    r = subprocess.run(AZ + ["rest", "--method", "GET", "--url",
                             f"https://graph.microsoft.com/v1.0/applications(appId='{APP}')",
                             "--only-show-errors"], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("  GET failed: " + (r.stderr or "")[:300])
    return json.loads(r.stdout)


app = get_app()
before = list((app.get("web") or {}).get("redirectUris") or [])
print(f"  before: {len(before)} redirect URIs")

if TARGET in before:
    sys.exit(f"  already present, nothing to do: {TARGET}")

after = before + [TARGET]

# additive only: every original URI must survive
missing = [u for u in before if u not in after]
if missing:
    sys.exit(f"  ABORT: would drop {len(missing)} existing URIs")
if len(after) != len(before) + 1:
    sys.exit(f"  ABORT: expected {len(before)+1} entries, built {len(after)}")

body_path = os.path.join(os.environ["TEMP"], "kcm2_patch_body.json")
json.dump({"web": {"redirectUris": after}}, open(body_path, "w"))

r = subprocess.run(AZ + ["rest", "--method", "PATCH", "--url",
                         f"https://graph.microsoft.com/v1.0/applications/{OBJ}",
                         "--headers", "Content-Type=application/json",
                         "--body", f"@{body_path}", "--only-show-errors"],
                   capture_output=True, text=True)
if r.returncode != 0:
    sys.exit("  PATCH failed: " + (r.stderr or "")[:400])
print("  PATCH accepted")

verify = list((get_app().get("web") or {}).get("redirectUris") or [])
print(f"\n  after : {len(verify)} redirect URIs")
print(f"  kcm2 present : {TARGET in verify}")
lost = [u for u in before if u not in verify]
print(f"  original URIs lost : {len(lost)}   (must be 0)")
for u in lost[:5]:
    print("    !", u)
print("\n  kcm hosts now registered:")
for u in verify:
    if "kcm" in u.lower():
        print("   ", u)
os.remove(body_path)

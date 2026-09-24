import os
import shutil

P = r"C:\Code\_fleetgen\Scripts\rb_bob_m365_hub_plugin_publish_001.py"
BACKUP = os.path.join(os.environ["TEMP"], "rb_bob_publish_backup.py")

NEW_VERSION = "90015.0.0"
NEW_SHA = "2f108ecd36c6b4d40aeffac239a5c991c36783c7f2eaff3868c9e35d1316099e"
OLD_VERSION = "90013.0.0"
OLD_SHA = "47e9e0885bf09cb7fb4933229404efb06aa04bff074ca60e0ab0eb700690e742"

raw = open(P, "rb").read()
shutil.copy2(P, BACKUP)

edits = [
    (f'EXPECTED_VERSION = "{OLD_VERSION}"'.encode(), f'EXPECTED_VERSION = "{NEW_VERSION}"'.encode()),
    (f'EXPECTED_ZIP_SHA256 = "{OLD_SHA}"'.encode(), f'EXPECTED_ZIP_SHA256 = "{NEW_SHA}"'.encode()),
    (b'EXPECTED_ACTION = "PUBLISH_AND_INSTALL_BOB_M365_HUB_PLUGIN_90013_0_0"',
     b'EXPECTED_ACTION = "PUBLISH_AND_INSTALL_BOB_M365_HUB_PLUGIN_90015_0_0"'),
]
for old, new in edits:
    if raw.count(old) != 1:
        raise SystemExit(f"  ABORT: anchor matched {raw.count(old)} times -> {old[:50]!r}")
    raw = raw.replace(old, new)

open(P, "wb").write(raw)
print(f"  backup: {BACKUP}")

text = raw.decode("utf-8", "replace")
for line in text.splitlines():
    if line.startswith(("EXPECTED_VERSION", "EXPECTED_ZIP_SHA256", "EXPECTED_ACTION", "RUNBOOK_ID", "EXPECTED_TEAMS_APP_ID", "EXPECTED_EXTERNAL_ID")):
        print("   ", line)

# residual references to the superseded build
stale = [l for l in text.splitlines() if OLD_VERSION in l or OLD_SHA in l or "90013_0_0" in l]
print(f"\n  residual 90013 references: {len(stale)}")
for s in stale:
    print("   ", s.strip()[:110])

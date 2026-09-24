import hashlib
import json
import os
import zipfile

ZIP = r"C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests\production_zips\bob-the-builder-copilot-manifest-v90015.0.0.zip"

raw = open(ZIP, "rb").read()
digest = hashlib.sha256(raw).hexdigest()
print(f"  zip   : {os.path.basename(ZIP)}")
print(f"  bytes : {len(raw)}")
print(f"  sha256: {digest}")

with zipfile.ZipFile(ZIP) as z:
    plugin = json.loads(z.read("korenet-tools-plugin.json").decode("utf-8-sig"))
    spec = json.loads(z.read("korenet-tools-openapi.json").decode("utf-8-sig"))
    decl = json.loads(z.read("declarative-agent-manifest.json").decode("utf-8-sig"))

ns = plugin.get("namespace")
ops = {o.get("operationId") for p in spec["paths"].values() for m, o in p.items()
       if isinstance(o, dict) and o.get("operationId")}
fns = {f.get("name") for f in plugin.get("functions", [])}
rff = set(plugin["runtimes"][0].get("run_for_functions", []))

print("\n  === pre-flight against the runbook's own checks ===")
print(f"   namespace alnum            : {isinstance(ns, str) and ns.isalnum()}  ({ns})")
print(f"   declarative description    : {bool(str(decl.get('description', '')).strip())}")
print(f"   auth == ApiKeyPluginVault  : {plugin['runtimes'][0]['auth'].get('type') == 'ApiKeyPluginVault'}")
print(f"   vault reference present    : {bool(str(plugin['runtimes'][0]['auth'].get('reference_id', '')).strip())}")
hub_ok = {"listMcpServers", "invokeMcp"}.issubset(ops)
print(f"   hub ops (listMcpServers+invokeMcp) present : {hub_ok}")
print(f"   operations - functions     : {sorted(ops - fns) or 'none'}")
print(f"   functions - operations     : {sorted(fns - ops) or 'none'}")
print(f"   operations - run_for       : {sorted(ops - rff) or 'none'}")
print(f"   run_for - operations       : {sorted(rff - ops) or 'none'}")

print("\n  === runbook copies on disk ===")
for p in [r"C:\Code\_fleetgen\Scripts\rb_bob_m365_hub_plugin_publish_001.py",
          r"C:\Code\korenetnew\Scripts\rb_bob_m365_hub_plugin_publish_001.py"]:
    print(f"   {'EXISTS ' if os.path.exists(p) else 'absent '} {p}")

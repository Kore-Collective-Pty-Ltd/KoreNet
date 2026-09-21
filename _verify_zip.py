import json
import zipfile

Z = r"C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests\production_zips\bob-the-builder-copilot-manifest-v90015.0.0.zip"

with zipfile.ZipFile(Z) as z:
    names = z.namelist()
    print(f"  entries: {len(names)}")
    for n in sorted(names):
        print("    ", n)

    plugin = json.loads(z.read("korenet-tools-plugin.json").decode("utf-8-sig"))
    spec = json.loads(z.read("korenet-tools-openapi.json").decode("utf-8-sig"))
    man = json.loads(z.read("manifest.json").decode("utf-8-sig"))

ops = sum(1 for p in spec["paths"].values() for m in p if m.lower() in ("get", "post", "put", "patch", "delete"))
fns = [f["name"] for f in plugin.get("functions", [])]
rff = []
for rt in plugin.get("runtimes", []):
    rff += list(rt.get("run_for_functions", []))

print("\n  === manifest ===")
print("   id      :", man.get("id"))
print("   version :", man.get("version"))

print("\n  === plugin ===")
print("   functions        :", len(fns))
print("   run_for_functions:", len(rff))
for i, rt in enumerate(plugin.get("runtimes", [])):
    a = rt.get("auth", {})
    print(f"   runtime[{i}] auth={a.get('type')} ref={a.get('reference_id')}")

print("\n  === openapi ===")
print("   operations       :", ops)
print("   security         :", spec.get("security"))
print("   securitySchemes  :", list(spec["components"]["securitySchemes"].keys()))
print("   AgentApiKey      :", json.dumps(spec["components"]["securitySchemes"].get("AgentApiKey")))
print("   servers          :", [s.get("url") for s in spec.get("servers", [])])

opids = {op.get("operationId") for p in spec["paths"].values() for m, op in p.items()
         if m.lower() in ("get", "post", "put", "patch", "delete")}
print("\n  === consistency ===")
print("   functions == operations :", len(fns) == ops)
print("   every fn has an opId    :", set(fns) <= opids)
print("   run_for == functions    :", sorted(rff) == sorted(fns))
print("   ManagedIdentity required:", any("ManagedIdentity" in (r or {}) for r in (spec.get("security") or [])))

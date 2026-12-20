import json, subprocess

def kget(args):
    return json.loads(subprocess.run(["kubectl","get",*args,"-A","-o","json"],capture_output=True,text=True).stdout or "{}")

KINDS = ["deployments","statefulsets","daemonsets","cronjobs","jobs"]
inline=set(); secref=set()
def podspec(obj, kind):
    if kind=="cronjobs":
        return obj["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    return obj["spec"]["template"]["spec"]

for kind in KINDS:
    d=kget([kind])
    for o in d.get("items",[]):
        ns=o["metadata"]["namespace"]; nm=o["metadata"]["name"]
        try: ps=podspec(o,kind)
        except Exception: continue
        for c in ps.get("containers",[])+ps.get("initContainers",[]):
            for e in c.get("env",[]):
                v=e.get("value") or ""
                if "korenetprog.postgres" in v and "Password=" in v:
                    inline.add(f"{ns}/{kind}/{nm}")
                skr=(e.get("valueFrom") or {}).get("secretKeyRef") or {}
                key=(skr.get("key","")+"|"+skr.get("name",""))
                if "onnection" in e.get("name","") or "ostgres" in key or "Db" in skr.get("key",""):
                    secref.add(f"{ns}/{kind}/{nm} -> {skr.get('name')}/{skr.get('key')}")

print("== INLINE plaintext Postgres password (count=%d) ==" % len(inline))
[print("  ",x) for x in sorted(inline)]
print("\n== secretKeyRef connection consumers (count=%d) ==" % len(secref))
[print("  ",x) for x in sorted(secref)]

import json, subprocess
def kget(kind):
    return json.loads(subprocess.run(["kubectl","get",kind,"-A","-o","json"],capture_output=True,text=True).stdout or "{}")
def podspec(o,kind):
    return o["spec"]["jobTemplate"]["spec"]["template"]["spec"] if kind=="cronjobs" else o["spec"]["template"]["spec"]
inline={}
for kind in ["deployments","statefulsets","daemonsets","cronjobs"]:
    for o in kget(kind).get("items",[]):
        ns=o["metadata"]["namespace"]; nm=o["metadata"]["name"]
        try: ps=podspec(o,kind)
        except Exception: continue
        keys=set()
        for c in ps.get("containers",[])+ps.get("initContainers",[]):
            for e in c.get("env",[]):
                v=e.get("value") or ""
                if "korenetprog.postgres" in v and "Password=" in v:
                    keys.add(e.get("name"))
        if keys: inline[f"{ns}/{kind}/{nm}"]=sorted(keys)
print("INLINE plaintext Postgres password consumers (count=%d):" % len(inline))
for k in sorted(inline): print("  ",k,"->",",".join(inline[k]))

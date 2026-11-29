
import json, subprocess, sys, time

CTX = "akskoreneet-admin"
NEWIMAGE = "korenetsacr.azurecr.io/korenet-api:7.7.7-evidence-9582b23fe0-net10"
MONO = "korenetsacr.azurecr.io/korenet-api"

def k(*args, capture=True):
    r = subprocess.run(["kubectl","--context",CTX]+list(args), capture_output=capture, text=True)
    return r

def mono_deploys():
    r = k("get","deploy","-A","-o","json")
    items = json.loads(r.stdout)["items"]
    out = []
    for d in items:
        ns, name = d["metadata"]["namespace"], d["metadata"]["name"]
        idxs = []
        for i,c in enumerate(d["spec"]["template"]["spec"]["containers"]):
            img = c["image"]
            if img.startswith(MONO+":") or img.startswith(MONO+"@") or img == MONO:
                idxs.append((i, c["image"]))
        if idxs:
            out.append((ns, name, idxs, d["status"].get("readyReplicas",0), d["spec"].get("replicas",1)))
    return out

def patch(ns, name, idxs):
    ops = [{"op":"replace","path":f"/spec/template/spec/containers/{i}/image","value":NEWIMAGE} for i,_ in idxs]
    r = k("patch","deploy",name,"-n",ns,"--type","json","-p",json.dumps(ops))
    return r.returncode == 0, r.stderr[-200:] if r.returncode else "ok"

def status(ns, name, timeout="90s"):
    r = k("rollout","status",f"deploy/{name}","-n",ns,"--timeout",timeout)
    return r.returncode == 0, (r.stdout+r.stderr).strip()[-160:]

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv)>1 else "list"
    if mode == "list":
        deps = mono_deploys()
        print(len(deps), "monolith deployments")
        for ns,name,idxs,ready,reps in sorted(deps):
            cur = idxs[0][1].split(":")[-1][-14:]
            print(f"{ns}/{name} ready={ready}/{reps} cur={cur}")
    elif mode == "wave":
        targets = sys.argv[2:]  # ns/name list
        for t in targets:
            ns, name = t.split("/")
            deps = dict(( (n,na), idxs) for n,na,idxs,_,_ in mono_deploys())
            idxs = deps.get((ns,name))
            if not idxs:
                print(t, "not a monolith deployment, skipping"); continue
            ok,msg = patch(ns,name,idxs)
            print(t, "patched" if ok else f"PATCH FAILED: {msg}")
            if ok:
                time.sleep(3)
                ok2, msg2 = status(ns, name)
                print(t, "ROLLOUT OK" if ok2 else f"ROLLOUT INCOMPLETE: {msg2}")

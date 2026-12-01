
import json, subprocess, sys, time

CTX="akskoreneet-admin"
NEWIMAGE="korenetsacr.azurecr.io/korenet-api@sha256:81052557e4f7870b9f20b3d209d4fcb3e29fcee777dcd80e6cfc5e15a99df18c"
MONO="korenetsacr.azurecr.io/korenet-api"
LOG=open("Scripts/wave27-rollout.log","a", buffering=1)

def log(*a):
    msg=" ".join(str(x) for x in a)
    print(msg); LOG.write(msg+"\n")

def k(*args):
    return subprocess.run(["kubectl","--context",CTX]+list(args),capture_output=True,text=True)

def mono_deploys():
    r=k("get","deploy","-A","-o","json")
    out=[]
    for d in json.loads(r.stdout)["items"]:
        ns,name=d["metadata"]["namespace"],d["metadata"]["name"]
        idxs=[]
        for i,c in enumerate(d["spec"]["template"]["spec"]["containers"]):
            img=c["image"]
            if (img.startswith(MONO+":") or img.startswith(MONO+"@")) and "81052557" not in img:
                idxs.append(i)
        if idxs: out.append((ns,name,idxs))
    return out

deps=mono_deploys()
log(f"{time.strftime('%H:%M:%S')} {len(deps)} deployments still off net10 image")
# skip bank-*/edge-node namespaces per instructions
deps=[d for d in deps if not d[0].startswith("bank-") and d[0]!="edge-node"]
log(f"{len(deps)} after bank/edge exclusions")
BATCH=25
for wstart in range(0,len(deps),BATCH):
    batch=deps[wstart:wstart+BATCH]
    log(f"wave {wstart//BATCH}: {len(batch)} deployments")
    for ns,name,idxs in batch:
        ops=[{"op":"replace","path":f"/spec/template/spec/containers/{i}/image","value":NEWIMAGE} for i in idxs]
        r=k("patch","deploy",name,"-n",ns,"--type","json","-p",json.dumps(ops))
        log(("OK  " if r.returncode==0 else "FAIL")+f" {ns}/{name}"+("" if r.returncode==0 else " "+r.stderr[-120:]))
    time.sleep(20)
log("ALL PATCHED")

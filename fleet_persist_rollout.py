import json, subprocess, sys, time

IMG = "korenetsacr.azurecr.io/bank-agent-node@sha256:54454fd260b8a7b57316ed6410d8a830ff6900e10ffdd3d84dc6e3930d4706c1"

def k(*args, inp=None):
    r = subprocess.run(["kubectl"] + list(args), capture_output=True, text=True, input=inp)
    return r.returncode, (r.stdout or "") + (r.stderr or "")

d = json.loads(subprocess.run(["kubectl","get","deploy","-A","-o","json"],capture_output=True,text=True).stdout)
targets = []
for item in d["items"]:
    ns = item["metadata"]["namespace"]; name = item["metadata"]["name"]
    if ns == "korenet" and name == "smbc-agent-node":
        continue
    spec = json.dumps(item["spec"]["template"]["spec"])
    if "edge-gateway-secrets" not in spec:
        continue
    cname = None
    for c in item["spec"]["template"]["spec"].get("containers", []):
        if "bank-agent-node" in c.get("image", ""):
            cname = c["name"]; break
    if not cname:
        continue
    targets.append((ns, name, cname))

print(f"{len(targets)} deployments")
ok = fail = 0
for ns, name, cname in targets:
    pvc = f"{name}-data"
    rc, out = k("apply","-f","-", inp=json.dumps({
        "apiVersion":"v1","kind":"PersistentVolumeClaim",
        "metadata":{"name":pvc,"namespace":ns},
        "spec":{"accessModes":["ReadWriteOnce"],"storageClassName":"managed-csi",
                "resources":{"requests":{"storage":"1Gi"}}}}))
    patch = {"spec":{"template":{"spec":{
        "securityContext":{"fsGroup":10001,"fsGroupChangePolicy":"OnRootMismatch"},
        "volumes":[{"name":"bank-agent-data","persistentVolumeClaim":{"claimName":pvc}}],
        "containers":[{"name":cname,"image":IMG,
            "env":[{"name":"INSTRUCTION_STORE_PATH","value":"/data/bank-agent-instructions.json"},
                   {"name":"HOLD_STORE_PATH","value":"/data/bank-agent-holds.json"}],
            "volumeMounts":[{"name":"bank-agent-data","mountPath":"/data"}]}]}}}}
    rc2, out2 = k("patch","deploy",name,"-n",ns,"--type=strategic","-p",json.dumps(patch))
    k("patch","deploy",name,"-n",ns,"--type=json","-p",json.dumps([
        {"op":"remove","path":"/spec/strategy/rollingUpdate"},
        {"op":"replace","path":"/spec/strategy/type","value":"Recreate"}]))
    if rc == 0 and rc2 == 0:
        ok += 1
    else:
        fail += 1
        print("FAIL", ns, name, (out2 or out)[:160])
print(f"patched {ok}, failed {fail}")

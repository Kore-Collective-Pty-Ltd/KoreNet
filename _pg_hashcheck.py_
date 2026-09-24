import json, base64, hashlib, glob, os, subprocess
# original snapshot
snaps=sorted(glob.glob(os.path.join(os.environ["TEMP"],"korenet_rollback_*","korenet-korenet-api_deploy.json")))
snap=json.load(open(snaps[-1]))
orig={}
for c in snap["spec"]["template"]["spec"]["containers"]:
    for e in c.get("env",[]):
        v=e.get("value") or ""
        if "korenetprog.postgres" in v and "Password=" in v:
            orig[e["name"]]=hashlib.sha256(v.encode()).hexdigest()[:16]
# current secret
sec=json.loads(subprocess.run(["kubectl","get","secret","korenet-korenet-api-db-connstrings","-n","default","-o","json"],capture_output=True,text=True).stdout)
cur={k:hashlib.sha256(base64.b64decode(val)).hexdigest()[:16] for k,val in sec["data"].items()}
print("orig keys:",len(orig),"secret keys:",len(cur))
allok=True
for k in sorted(orig):
    match = orig[k]==cur.get(k)
    allok = allok and match
    print(f"  {k}: {'MATCH' if match else 'MISMATCH'}")
print("ALL VALUES IDENTICAL:" , allok)

"""Swap a spoofed deployment onto a real image, with backup + fail-closed guards.

Refuses to touch an ArgoCD-tracked deployment (the patch would just be reverted,
which looks like success and isn't). Backs up to _rollback/ first, server-dry-runs,
then applies and waits for rollout.

  python _deploy_real_image.py <deploy> <image> [--ns default] [--port 8080]
                               [--extra-port 50051:grpc] [--env NAME=SECRETKEY]
"""
import argparse
import json
import pathlib
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("image")
ap.add_argument("--ns", default="default")
ap.add_argument("--port", type=int, default=8080)
ap.add_argument("--extra-port", action="append", default=[], help="PORT:NAME")
ap.add_argument("--secret", default="korenet-secrets")
ap.add_argument("--env", action="append", default=[], help="NAME=SECRETKEY from --secret")
ap.add_argument("--add-secret", action="store_true",
                help="inject envFrom --secret. Off by default: this grants the workload every key "
                     "in that secret, which is a privilege escalation for a service that had none.")
ap.add_argument("--health", default="/health", help="path used by readiness/liveness probes")
ap.add_argument("--context", default="akskoreneet", help="kube context (current-context drifts)")
ap.add_argument("--apply", action="store_true", help="without this, dry-run only")
a = ap.parse_args()


def kube(args, **kw):
    return subprocess.run(["kubectl", "--context", a.context, "--request-timeout=90s"] + args,
                          capture_output=True, text=True, **kw)


r = kube(["get", "deploy", a.name, "-n", a.ns, "-o", "json"])
if r.returncode != 0:
    sys.exit(f"  deploy {a.ns}/{a.name} not found")
d = json.loads(r.stdout)

tracking = d["metadata"].get("annotations", {}).get("argocd.argoproj.io/tracking-id")
if tracking:
    sys.exit(f"  REFUSING: {a.ns}/{a.name} is ArgoCD-tracked ({tracking}).\n"
             "  An imperative patch would be reverted. Change the chart instead.")

c = d["spec"]["template"]["spec"]["containers"][0]
cname = c["name"]

back = pathlib.Path("_rollback")
back.mkdir(exist_ok=True)
bf = back / f"deploy_{a.ns}__{a.name}.json"
bf.write_text(json.dumps(d, indent=2), encoding="utf-8")
print(f"  backup     : {bf}")
print(f"  current    : {c.get('image')}")

ports = [{"containerPort": a.port, "name": "http", "protocol": "TCP"}]
for ep in a.extra_port:
    p, n = ep.split(":", 1)
    ports.append({"containerPort": int(p), "name": n, "protocol": "TCP"})

env = []
for e in a.env:
    n, k = e.split("=", 1)
    env.append({"name": n, "valueFrom": {"secretKeyRef": {"name": a.secret, "key": k}}})

container = {
    "name": cname,
    "image": a.image,
    "command": None,
    "args": None,
    "ports": ports,
    "readinessProbe": {"httpGet": {"path": a.health, "port": a.port},
                       "initialDelaySeconds": 10, "periodSeconds": 10,
                       "timeoutSeconds": 5, "failureThreshold": 3},
    "livenessProbe": {"httpGet": {"path": a.health, "port": a.port},
                      "initialDelaySeconds": 30, "periodSeconds": 20,
                      "timeoutSeconds": 5, "failureThreshold": 3},
}
if a.add_secret:
    container["envFrom"] = [{"secretRef": {"name": a.secret, "optional": True}}]
    print(f"  creds      : ADDING envFrom {a.secret} (explicitly requested)")
else:
    existing = c.get("envFrom")
    print(f"  creds      : preserved as-is ({json.dumps(existing) if existing else 'none'})")
if env:
    container["env"] = env

patch = {"spec": {
    "strategy": {"type": "RollingUpdate",
                 "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
    "template": {"spec": {"containers": [container]}}}}

pf = pathlib.Path("_patch_tmp.json")
pf.write_text(json.dumps(patch), encoding="utf-8")

dry = kube(["patch", "deploy", a.name, "-n", a.ns, "--type=strategic",
            "--patch-file", str(pf), "--dry-run=server"])
print("  dry-run    : " + (dry.stdout or dry.stderr).strip())
if dry.returncode != 0:
    pf.unlink(missing_ok=True)
    sys.exit("  aborted - dry-run failed")

if not a.apply:
    pf.unlink(missing_ok=True)
    print("  (dry-run only; pass --apply to execute)")
    sys.exit(0)

out = kube(["patch", "deploy", a.name, "-n", a.ns, "--type=strategic", "--patch-file", str(pf)])
print("  apply      : " + (out.stdout or out.stderr).strip())
pf.unlink(missing_ok=True)

st = subprocess.run(["kubectl", "--context", a.context, "rollout", "status", f"deploy/{a.name}", "-n", a.ns,
                     "--timeout=240s", "--request-timeout=250s"],
                    capture_output=True, text=True)
print("  rollout    : " + (st.stdout or st.stderr).strip().splitlines()[-1])
if st.returncode != 0:
    print(f"  !! rollout failed - restore with:\n"
          f"     kubectl replace -f {bf} --force")

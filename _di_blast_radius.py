"""Enumerate every service descriptor a module cannot construct.

Runs the image with ASPNETCORE_ENVIRONMENT=Development (ValidateOnBuild), captures the
startup AggregateException and summarises: which concrete types fail, and which missing
dependencies cause it. Read-only - the pod is deleted afterwards.

  python _di_blast_radius.py <image> [--ns default] [--context akskoreneet]
"""
import argparse
import collections
import json
import re
import subprocess
import time
import uuid

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("--ns", default="default")
ap.add_argument("--context", default="akskoreneet")
ap.add_argument("--secret", default="korenet-secrets")
a = ap.parse_args()

pod = "di-" + uuid.uuid4().hex[:8]
overrides = {"spec": {"containers": [{
    "name": pod, "image": a.image,
    "env": [{"name": "ASPNETCORE_ENVIRONMENT", "value": "Development"}],
    "envFrom": [{"secretRef": {"name": a.secret, "optional": True}}],
}]}}


def kube(args):
    return subprocess.run(["kubectl", "--context", a.context, "--request-timeout=90s"] + args,
                          capture_output=True, text=True)


kube(["run", pod, "-n", a.ns, "--image", a.image, "--restart=Never",
      "--overrides=" + json.dumps(overrides)])

logs = ""
for _ in range(25):
    time.sleep(8)
    logs = kube(["logs", pod, "-n", a.ns, "--tail=4000"]).stdout
    if "Unhandled exception" in logs or "Application started" in logs:
        break

kube(["delete", "pod", pod, "-n", a.ns, "--ignore-not-found", "--wait=false"])

if "Unhandled exception" not in logs:
    print("  no startup DI failure (container built its service graph cleanly)")
    raise SystemExit(0)

pat = re.compile(r"Unable to resolve service for type '([^']+)' while attempting to activate '([^']+)'")
pairs = pat.findall(logs)
missing = collections.Counter(m for m, _ in pairs)
failing = sorted({f for _, f in pairs})

print(f"  unconstructible concrete types : {len(failing)}")
print(f"  distinct missing dependencies  : {len(missing)}")
print("  --- missing dependencies (root causes) ---")
for dep, n in missing.most_common():
    print(f"    {n:>4}x  {dep}")
print("  --- affected types ---")
for f in failing:
    print(f"    {f}")

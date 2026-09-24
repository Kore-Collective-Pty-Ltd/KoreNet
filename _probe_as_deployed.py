"""Probe a new image using the LIVE deployment's own pod spec.

For financial services the question is not "does the image serve" but "what does this
service do on startup with the exact credentials it already holds". Approximating the
env is not good enough, so this clones the real pod template, swaps only the image and
drops the spoof command, then reports startup behaviour.

  python _probe_as_deployed.py <deploy> <image> [--ns default]
"""
import argparse
import json
import re
import subprocess
import time
import uuid

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("image")
ap.add_argument("--ns", default="default")
ap.add_argument("--context", default="akskoreneet")
a = ap.parse_args()

# things a settlement/escrow service might do on its own that we must notice
ALARM = re.compile(
    r"settl|payout|transfer|release|disburs|debit|credit|posting|execute|"
    r"broadcast|anchor|mint|burn|sign(ed|ing)? transaction", re.I)


def kube(args):
    return subprocess.run(["kubectl", "--context", a.context, "--request-timeout=90s"] + args,
                          capture_output=True, text=True)


d = json.loads(kube(["get", "deploy", a.name, "-n", a.ns, "-o", "json"]).stdout)
tpl = d["spec"]["template"]
pod = f"asdep-{uuid.uuid4().hex[:8]}"

spec = json.loads(json.dumps(tpl["spec"]))
for c in spec.get("containers", []):
    c.pop("command", None)
    c.pop("args", None)
    c.pop("readinessProbe", None)
    c.pop("livenessProbe", None)
    if c["name"] == d["spec"]["template"]["spec"]["containers"][0]["name"]:
        c["image"] = a.image
spec["restartPolicy"] = "Never"

manifest = {"apiVersion": "v1", "kind": "Pod",
            "metadata": {"name": pod, "namespace": a.ns,
                         "labels": {"probe": "as-deployed"}},
            "spec": spec}

print(f"  pod={pod}  image={a.image}")
print("  running with the deployment's OWN credentials (already present today)")
r = subprocess.run(["kubectl", "--context", a.context, "apply", "-f", "-"],
                   input=json.dumps(manifest), capture_output=True, text=True)
if r.returncode != 0:
    print("  " + (r.stderr or r.stdout).strip()[:300])
    raise SystemExit(1)

for _ in range(22):
    time.sleep(8)
    st = json.loads(kube(["get", "pod", pod, "-n", a.ns, "-o", "json"]).stdout).get("status", {})
    cs = (st.get("containerStatuses") or [{}])[0]
    if cs.get("ready") or st.get("phase") in ("Failed", "Succeeded"):
        break
print(f"  phase={st.get('phase')} ready={cs.get('ready')} restarts={cs.get('restartCount')}")

logs = kube(["logs", pod, "-n", a.ns, "--tail=120"]).stdout
hits = [l.strip() for l in logs.splitlines() if ALARM.search(l)]
print(f"  log lines suggesting autonomous financial activity: {len(hits)}")
for h in hits[:12]:
    print("   ! " + re.sub(r"\s+", " ", h)[:150])
if not hits:
    print("   (none - startup is inert)")

kube(["delete", "pod", pod, "-n", a.ns, "--ignore-not-found", "--wait=false"])
print("  probe pod deleted")

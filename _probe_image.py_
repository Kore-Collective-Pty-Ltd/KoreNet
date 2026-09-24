"""Probe a candidate image in a throwaway pod before deploying it.

Verifies the thing that pod-Ready cannot: that the app actually serves.
Run with --dev to force ASPNETCORE_ENVIRONMENT=Development, which enables
ValidateOnBuild and turns lazy Production DI failures into a startup crash.

  python _probe_image.py <image> [--ns default] [--port 8080] [--dev]
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

PATHS = ["/health", "/health/ready", "/", "/made-up-route-xyz"]

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("--ns", default="default")
ap.add_argument("--port", type=int, default=8080)
ap.add_argument("--dev", action="store_true")
ap.add_argument("--secret", default="korenet-secrets")
ap.add_argument("--env", action="append", default=[], help="NAME=SECRETKEY from --secret")
ap.add_argument("--path", action="append", default=[], help="extra path to probe")
ap.add_argument("--health", default="/health", help="path used for the real-app verdict")
ap.add_argument("--context", default="akskoreneet", help="kube context (current-context drifts)")
ap.add_argument("--no-secret", action="store_true",
                help="do not mount production secrets. Use for financial/settlement images - a probe "
                     "pod with real creds is fully live and will run background work.")
a = ap.parse_args()

PATHS = list(dict.fromkeys([a.health] + PATHS + a.path))

pod = "probe-" + uuid.uuid4().hex[:8]
local = 18900 + (uuid.uuid4().int % 90)

env = []
if a.dev:
    env.append({"name": "ASPNETCORE_ENVIRONMENT", "value": "Development"})
for e in a.env:
    n, k = e.split("=", 1)
    env.append({"name": n, "valueFrom": {"secretKeyRef": {"name": a.secret, "key": k}}})

overrides = {"spec": {"containers": [{
    "name": pod, "image": a.image, "env": env,
    "envFrom": [] if a.no_secret else [{"secretRef": {"name": a.secret, "optional": True}}],
}]}}


def kube(args, **kw):
    return subprocess.run(["kubectl", "--context", a.context, "--request-timeout=60s"] + args,
                          capture_output=True, text=True, **kw)


print(f"  pod={pod}  image={a.image}")
kube(["run", pod, "-n", a.ns, "--image", a.image, "--restart=Never",
      "--overrides=" + json.dumps(overrides)])

ready = False
for _ in range(20):
    time.sleep(6)
    r = kube(["get", "pod", pod, "-n", a.ns, "-o", "json"])
    if r.returncode != 0:
        continue
    st = json.loads(r.stdout).get("status", {})
    cs = (st.get("containerStatuses") or [{}])[0]
    phase = st.get("phase")
    if cs.get("ready"):
        ready = True
        print(f"  phase={phase} ready=True restarts={cs.get('restartCount')}")
        break
    if phase in ("Failed", "Succeeded") or (cs.get("restartCount") or 0) > 1:
        print(f"  phase={phase} ready=False restarts={cs.get('restartCount')}  <-- crash loop")
        break

logs = kube(["logs", pod, "-n", a.ns, "--tail=60"]).stdout
if not ready:
    for line in logs.splitlines():
        if re.search(r"Unhandled|Exception|error|fail", line, re.I):
            print("   ! " + line.strip()[:170])
else:
    pf = subprocess.Popen(["kubectl", "--context", a.context, "port-forward", "-n", a.ns, f"pod/{pod}",
                           f"{local}:{a.port}", "--request-timeout=0"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(8)

    def fetch(path):
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{local}{path}")
            with urllib.request.urlopen(req, timeout=12) as resp:
                return resp.status, resp.read(90).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read(90).decode("utf-8", "replace")
        except Exception as ex:
            return "ERR", str(ex)[:70]

    # the forward can lose the race with a slow first pull; restart it once
    if fetch(a.health)[0] == "ERR":
        pf.terminate()
        time.sleep(3)
        pf = subprocess.Popen(["kubectl", "--context", a.context, "port-forward", "-n", a.ns, f"pod/{pod}",
                               f"{local}:{a.port}", "--request-timeout=0"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(12)

    verdict = []
    for p in PATHS:
        code, body = fetch(p)
        body = re.sub(r"\s+", " ", body).strip()
        print(f"  {p:<22} {code}  {body[:70]}")
        verdict.append((p, code))
    pf.terminate()

    bogus = dict(verdict).get("/made-up-route-xyz")
    health = dict(verdict).get(a.health)
    if bogus == 404 and health == 200:
        print("  VERDICT: real app (health 200, bogus 404)")
    elif bogus == 200:
        print("  VERDICT: *** SUSPECT - bogus path returns 200, likely a catch-all/spoof ***")
    else:
        print(f"  VERDICT: *** NOT SERVING - health={health} bogus={bogus} ***")

kube(["delete", "pod", pod, "-n", a.ns, "--ignore-not-found", "--wait=false"])
print("  probe pod deleted")

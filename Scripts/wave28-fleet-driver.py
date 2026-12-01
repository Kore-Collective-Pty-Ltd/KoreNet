#!/usr/bin/env python3
"""Wave-28 migration-gate monolith rollout driver.

Usage: python Scripts/wave28-fleet-driver.py <full-image-or-digest> [--apply] [--priority-current=<substr>]

Default mode is a dry-run ordering report. With --apply, patches the primary
ingress first and waits for it before rolling deployments stranded on a
priority/broken current image, crashloop victims, and then the remaining
monolith fleet in bounded batches. bank-* and edge-node namespaces are
excluded by policy.
"""
import json
import subprocess
import sys
import time

CTX = "akskoreneet-admin"
MONO = "korenetsacr.azurecr.io/korenet-api"
LOG_PATH = "Scripts/wave28-rollout.log"


def k(*args):
    return subprocess.run(["kubectl", "--context", CTX, *args], capture_output=True, text=True)


def log(msg):
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def get_json(*args):
    r = k(*args, "-o", "json")
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def monolith_deployments():
    data = get_json("get", "deploy", "-A")
    out = []
    for d in data["items"]:
        ns = d["metadata"]["namespace"]
        name = d["metadata"]["name"]
        if ns.startswith("bank-") or ns == "edge-node":
            continue
        idxs = []
        images = []
        for i, c in enumerate(d["spec"]["template"]["spec"]["containers"]):
            img = c["image"]
            if img.startswith(MONO + ":") or img.startswith(MONO + "@") or img == MONO:
                idxs.append(i)
                images.append(img)
        if idxs:
            out.append({
                "ns": ns,
                "name": name,
                "idxs": idxs,
                "images": images,
                "ready": d["status"].get("readyReplicas", 0),
                "desired": d["spec"].get("replicas", 1),
            })
    return out


def crashloop_deployments():
    pods = get_json("get", "pods", "-A")
    result = set()
    for pod in pods["items"]:
        statuses = pod.get("status", {}).get("containerStatuses", [])
        bad = any(
            s.get("state", {}).get("waiting", {}).get("reason") in ("CrashLoopBackOff", "Error")
            for s in statuses
        )
        if not bad:
            continue
        ns = pod["metadata"]["namespace"]
        for owner in pod["metadata"].get("ownerReferences", []):
            if owner.get("kind") != "ReplicaSet":
                continue
            # ReplicaSet names are <deployment>-<pod-template-hash>; the hash
            # never contains a hyphen, so one rsplit recovers the deployment.
            rs_name = owner.get("name", "")
            if "-" in rs_name:
                result.add((ns, rs_name.rsplit("-", 1)[0]))
    return result


def patch_deploy(dep, image):
    ops = [
        {"op": "replace", "path": f"/spec/template/spec/containers/{i}/image", "value": image}
        for i in dep["idxs"]
    ]
    return k("patch", "deploy", dep["name"], "-n", dep["ns"], "--type", "json", "-p", json.dumps(ops))


def rollout_status(ns, name, timeout):
    return k("rollout", "status", f"deploy/{name}", "-n", ns, "--timeout", timeout)


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit("usage: wave28-fleet-driver.py <image> [--apply]")
    image = sys.argv[1]
    apply = "--apply" in sys.argv[2:]
    priority_current = next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--priority-current=")), None)
    deps = monolith_deployments()
    crash = crashloop_deployments()
    pending = [d for d in deps if image not in d["images"]]

    def has_priority_image(d):
        return priority_current and any(priority_current in img for img in d["images"])

    def rank(d):
        key = (d["ns"], d["name"])
        if key == ("default", "korenet-api"):
            return (0, key)
        if has_priority_image(d):
            return (1, key)
        if key in crash:
            return (2, key)
        if d["ready"] != d["desired"]:
            return (3, key)
        return (4, key)

    pending.sort(key=rank)
    log(f"image={image} monolith={len(deps)} pending={len(pending)} crashloop-deployments={len(crash)} apply={apply}")
    for d in pending[:40]:
        key = (d["ns"], d["name"])
        marker = "PRIMARY" if key == ("default", "korenet-api") else "BADIMG" if has_priority_image(d) else "CRASH" if key in crash else "UNREADY" if d["ready"] != d["desired"] else "fleet"
        log(f"order {marker} {d['ns']}/{d['name']} ready={d['ready']}/{d['desired']}")
    if len(pending) > 40:
        log(f"order ... {len(pending)-40} additional fleet deployments omitted")
    if not apply:
        return 0

    primary_existing = next((d for d in deps if (d["ns"], d["name"]) == ("default", "korenet-api")), None)
    primary = next((d for d in pending if (d["ns"], d["name"]) == ("default", "korenet-api")), None)
    rest = list(pending)
    if primary_existing:
        if primary:
            r = patch_deploy(primary, image)
            log(("OK  " if r.returncode == 0 else "FAIL") + " primary default/korenet-api patch " + (r.stderr[-180:] if r.returncode else ""))
            if r.returncode != 0:
                return 2
            rest = [d for d in rest if d is not primary]
        else:
            rest = [d for d in rest if (d["ns"], d["name"]) != ("default", "korenet-api")]
        # Always prove the ingress rollout before touching the fleet. The primary
        # may already have been patched manually; in that case it is not pending,
        # but it still must converge before victims/batches are patched.
        log("waiting for primary ingress rollout (maxUnavailable=0 preserves old serving replicas)")
        st = rollout_status("default", "korenet-api", "10m")
        log(("OK  " if st.returncode == 0 else "FAIL") + " primary rollout " + (st.stdout + st.stderr).strip()[-240:])
        if st.returncode != 0:
            log("aborting fleet rollout because primary ingress did not converge")
            return 3

    # Deployments already stranded on a known-bad image first (they are rollback-
    # impossible because old-image replacements re-enter the migration convoy),
    # then crashlooping/unready victims, then the broader fleet. Batches bound churn.
    victims = [d for d in rest if has_priority_image(d) or (d["ns"], d["name"]) in crash or d["ready"] != d["desired"]]
    normal = [d for d in rest if d not in victims]
    ordered = victims + normal
    batch_size = 15
    for start in range(0, len(ordered), batch_size):
        batch = ordered[start:start + batch_size]
        log(f"patching batch {start // batch_size}: {len(batch)} deployments")
        for dep in batch:
            r = patch_deploy(dep, image)
            log(("OK  " if r.returncode == 0 else "FAIL") + f" {dep['ns']}/{dep['name']}" + ("" if r.returncode == 0 else " " + r.stderr[-160:]))
        if start + batch_size < len(ordered):
            time.sleep(30)
    log("ALL PATCHED")
    return 0


if __name__ == "__main__":
    sys.exit(main())

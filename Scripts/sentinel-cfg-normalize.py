#!/usr/bin/env python3
"""Normalize sentinel/krpt config mounts across the monolith fleet.

Wave30 crash root cause: the app resolves Sentinel:ConfigBasePath to "config"
(=> /app/config) but most fleet deployments mount the configmaps at
/config/sentinel+/config/krpt, some lack mounts/volumes entirely, and a few set
env overrides. This script applies ONE uniform strategic-merge patch per
monolith deployment:

  volumes:  sentinel-config (CM sentinel-escalation-files, optional)
            krpt-config     (CM krpt-config-files, optional)
  mounts:   /korenet-cfg/sentinel + /korenet-cfg/krpt  (additional, non-conflicting)
  env:      Sentinel__ConfigBasePath=/korenet-cfg

Strategic merge keys (volumes=name, volumeMounts=mountPath, env=name) make this
idempotent and non-destructive to legacy mounts. Deployments already healthy on
wave30 are skipped to avoid pointless re-rolls.
"""
import json
import subprocess
import sys
import time

CTX = "akskoreneet-admin"
MONO = "korenetsacr.azurecr.io/korenet-api"
WAVE30 = "b8262b12"
LOG = "Scripts/sentinel-cfg-normalize.log"


def k(*args):
    return subprocess.run(["kubectl", "--context", CTX, *args], capture_output=True, text=True)


def log(msg):
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def main():
    apply = "--apply" in sys.argv
    d = json.loads(k("get", "deploy", "-A", "-o", "json").stdout)
    patched = skipped = healthy = failed = 0
    for dep in d["items"]:
        ns = dep["metadata"]["namespace"]
        name = dep["metadata"]["name"]
        if ns.startswith("bank-") or ns == "edge-node":
            continue
        spec = dep["spec"]["template"]["spec"]
        mono_idxs = [i for i, c in enumerate(spec["containers"])
                     if "korenetsacr" in c.get("image", "") and "korenet-api" in c["image"] and "client" not in c["image"]]
        if not mono_idxs:
            continue
        # skip deployments fully converged + healthy on wave30
        imgs = [c.get("image", "") for c in spec["containers"]]
        on_wave30 = any(WAVE30 in i for i in imgs)
        ready = dep["status"].get("readyReplicas", 0)
        desired = dep["spec"].get("replicas", 1)
        updated = dep["status"].get("updatedReplicas", 0)
        if on_wave30 and ready == desired and updated == desired:
            healthy += 1
            continue
        containers_patch = []
        for i in mono_idxs:
            cname = spec["containers"][i]["name"]
            containers_patch.append({
                "name": cname,
                "env": [{"name": "Sentinel__ConfigBasePath", "value": "/korenet-cfg"}],
                "volumeMounts": [
                    {"name": "sentinel-config", "mountPath": "/korenet-cfg/sentinel"},
                    {"name": "krpt-config", "mountPath": "/korenet-cfg/krpt"},
                ],
            })
        patch = {
            "spec": {"template": {"spec": {
                "volumes": [
                    {"name": "sentinel-config", "configMap": {"name": "sentinel-escalation-files", "optional": True}},
                    {"name": "krpt-config", "configMap": {"name": "krpt-config-files", "optional": True}},
                ],
                "containers": containers_patch,
            }}}
        }
        skipped += 0
        if not apply:
            log(f"DRY {ns}/{name}")
            patched += 1
            continue
        r = k("patch", "deploy", name, "-n", ns, "--type", "strategic", "-p", json.dumps(patch))
        if r.returncode == 0:
            patched += 1
            log(f"OK   {ns}/{name}")
        else:
            failed += 1
            log(f"FAIL {ns}/{name} {r.stderr[-200:]}")
    log(f"done patched={patched} healthy-skipped={healthy} failed={failed} apply={apply}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

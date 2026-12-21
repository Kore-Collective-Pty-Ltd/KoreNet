#!/usr/bin/env python3
"""Sentinel config normalization v2 — self-defined flat-projection volumes.

v1 flaw: it reused the legacy sentinel-config volume, which exists in two
flavours — plain (keys land flat at the mountpoint) and items-projected (keys
already remapped to sentinel/ subpaths). Mounting the items-projected flavour
at /korenet-cfg/sentinel double-nests the files and the loader still misses
them.

v2 adds our OWN volumes with explicit flat items projections, independent of
whatever the legacy volumes look like:

  kcfg-sentinel: CM sentinel-escalation-files, items flat -> mount /korenet-cfg/sentinel
  kcfg-krpt:     CM krpt-config-files,        items flat -> mount /korenet-cfg/krpt
  env: Sentinel__ConfigBasePath=/korenet-cfg

volumeMounts merge by mountPath, so this replaces v1's entries at the same
paths. Volumes merge by name; new names leave legacy volumes untouched.
"""
import json
import subprocess
import sys
import time

CTX = "akskoreneet-admin"
LOG = "Scripts/sentinel-cfg-normalize.log"
SENTINEL_FILES = ["sentinel.core.yaml", "sla_overrides.yaml", "escalation_policy.yaml",
                  "documents.yaml", "templates.yaml", "dashboard.schema.json"]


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
    patched = already = absent = failed = 0
    sentinel_items = [{"key": f, "path": f} for f in SENTINEL_FILES]
    for dep in d["items"]:
        ns = dep["metadata"]["namespace"]
        name = dep["metadata"]["name"]
        if ns.startswith("bank-") or ns == "edge-node":
            continue
        spec = dep["spec"]["template"]["spec"]
        mono = [c for c in spec["containers"]
                if "korenetsacr" in c.get("image", "") and "korenet-api" in c["image"] and "client" not in c["image"]]
        if not mono:
            continue
        containers_patch = []
        skip = True
        for c in mono:
            mounts = {m["mountPath"]: m["name"] for m in c.get("volumeMounts", [])}
            env = {e["name"]: e.get("value") for e in c.get("env", [])}
            if (mounts.get("/korenet-cfg/sentinel") == "kcfg-sentinel"
                    and mounts.get("/korenet-cfg/krpt") == "kcfg-krpt"
                    and env.get("Sentinel__ConfigBasePath") == "/korenet-cfg"):
                continue
            skip = False
            containers_patch.append({
                "name": c["name"],
                "env": [{"name": "Sentinel__ConfigBasePath", "value": "/korenet-cfg"}],
                "volumeMounts": [
                    {"name": "kcfg-sentinel", "mountPath": "/korenet-cfg/sentinel"},
                    {"name": "kcfg-krpt", "mountPath": "/korenet-cfg/krpt"},
                ],
            })
        if skip:
            already += 1
            continue
        patch = {
            "spec": {"template": {"spec": {
                "volumes": [
                    {"name": "kcfg-sentinel", "configMap": {
                        "name": "sentinel-escalation-files", "optional": True, "items": sentinel_items}},
                    {"name": "kcfg-krpt", "configMap": {
                        "name": "krpt-config-files", "optional": True,
                        "items": [{"key": "triggers.yaml", "path": "triggers.yaml"}]}},
                ],
                "containers": containers_patch,
            }}}
        }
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
    log(f"v2 done patched={patched} already-correct={already} failed={failed} apply={apply}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

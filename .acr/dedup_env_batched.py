#!/usr/bin/env python3
"""Batched dedupe of duplicate env keys across korenet-namespace deployments.

Restorative only: keeps the LAST occurrence of each env key (K8s already uses
last-wins, so effective values are unchanged) and removes earlier duplicates so
the objects become valid for ArgoCD structured-merge-diff. Backs everything up
first, patches in batches to avoid a thundering-herd of rollouts.
"""
import json
import os
import subprocess
import sys
import time

NS = "korenet"
BATCH = 25
SLEEP = 12
BACKUP_DIR = ".acr/kco-backup"

os.makedirs(BACKUP_DIR, exist_ok=True)

r = subprocess.run(["kubectl", "get", "deploy", "-n", NS, "-o", "json"],
                   capture_output=True, text=True)
if r.returncode != 0:
    print("FATAL: kubectl get deploy failed:", r.stderr[:200]); sys.exit(2)
data = json.loads(r.stdout)

with open(os.path.join(BACKUP_DIR, "all-deploys-backup.json"), "w", encoding="utf-8") as f:
    json.dump(data, f)
print(f"backup written: {BACKUP_DIR}/all-deploys-backup.json ({len(data['items'])} deploys)", flush=True)

tasks = []
for dep in data["items"]:
    name = dep["metadata"]["name"]
    ops = []
    for idx, c in enumerate(dep["spec"]["template"]["spec"]["containers"]):
        env = c.get("env", [])
        last = {}
        for i, e in enumerate(env):
            last[e["name"]] = i
        deduped = [e for i, e in enumerate(env) if last[e["name"]] == i]
        if len(deduped) != len(env):
            ops.append({"op": "replace",
                        "path": f"/spec/template/spec/containers/{idx}/env",
                        "value": deduped})
    if ops:
        tasks.append((name, ops))

print(f"deployments needing dedupe: {len(tasks)}", flush=True)

ok = fail = 0
failed = []
for bi in range(0, len(tasks), BATCH):
    batch = tasks[bi:bi + BATCH]
    print(f"--- batch {bi // BATCH + 1}/{(len(tasks)+BATCH-1)//BATCH} ({len(batch)} deploys) ---", flush=True)
    for name, ops in batch:
        p = subprocess.run(
            ["kubectl", "patch", "deploy", name, "-n", NS, "--type=json", "-p", json.dumps(ops)],
            capture_output=True, text=True)
        if p.returncode == 0:
            ok += 1
        else:
            fail += 1
            failed.append((name, (p.stderr or "").strip()[:100]))
    print(f"   progress: ok={ok} fail={fail}", flush=True)
    if bi + BATCH < len(tasks):
        time.sleep(SLEEP)

print(f"DONE ok={ok} fail={fail}", flush=True)
for n, e in failed[:25]:
    print(f"  FAIL {n}: {e}", flush=True)

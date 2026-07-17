import json
import subprocess


def kubectl(args):
    return subprocess.run(["kubectl", *args], capture_output=True, text=True, timeout=120)


total = 0
for phase in ("Succeeded", "Failed"):
    out = kubectl(["get", "pods", "-A", "--field-selector", f"status.phase=={phase}", "-o", "json"])
    try:
        items = json.loads(out.stdout).get("items", [])
    except Exception:
        print(f"phase {phase}: parse error {out.stderr[:200]}")
        continue
    by_ns = {}
    for it in items:
        ns = it["metadata"]["namespace"]
        nm = it["metadata"]["name"]
        by_ns.setdefault(ns, []).append(nm)
    cnt = sum(len(v) for v in by_ns.values())
    print(f"phase {phase}: {cnt} pods across {len(by_ns)} namespaces")
    for ns, names in by_ns.items():
        for i in range(0, len(names), 50):
            batch = names[i:i + 50]
            kubectl(["delete", "pod", "-n", ns, *batch, "--ignore-not-found", "--wait=false"])
        total += len(names)
        print(f"  ns={ns}: deleted {len(names)}")
print(f"TOTAL stale pods deleted: {total}")

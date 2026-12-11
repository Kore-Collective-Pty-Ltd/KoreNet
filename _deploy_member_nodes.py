#!/usr/bin/env python3
"""Deploy USETTL member node workloads (agent-node + ledger-sync-worker +
pairing-manifest secret) for members that lack them — cloned from the
hsbc-uk deployment pattern."""
import json, subprocess, sys, tempfile, os

NS = "korenet"
MEMBERS_JSON = r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl\usettl.json"
MEMBERS_DIR = r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl\members"

def sh(args, inp=None):
    r = subprocess.run(args, input=inp, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr

def get(kind, name):
    c, o, _ = sh(["kubectl", "get", kind, name, "-n", NS, "-o", "json"])
    return json.loads(o) if c == 0 else None

def apply(obj):
    c, o, e = sh(["kubectl", "apply", "-f", "-"], json.dumps(obj))
    return c, o.strip() or e.strip()

def bic_of(m):
    pid = m.get("pairingId") or ""
    p = pid.split("-")
    return p[1] if pid.startswith("BAP-") and len(p) > 1 and p[1] else (m["bankNodeId"].upper().replace("-", "") + "XX")[:8] + "XX"

registry = json.load(open(MEMBERS_JSON, encoding="utf-8"))
tpl_node = get("deploy", "hsbc-uk-agent-node")
tpl_sync = get("deploy", "hsbc-uk-ledger-sync-worker")
assert tpl_node and tpl_sync, "templates missing"

_, out, _ = sh(["kubectl", "get", "deploy", "-n", NS, "-o", "json"])
existing = {d["metadata"]["name"] for d in json.loads(out)["items"]}

results = []
for m in registry["members"]:
    slug = m["bankNodeId"]
    if m.get("membership") == "REVOKED":
        continue
    bic = bic_of(m)
    key = slug.upper().replace("-", "_")
    node_name, sync_name, sec_name = f"{slug}-agent-node", f"{slug}-ledger-sync-worker", f"{slug}-pairing-manifest"

    # pairing-manifest secret
    if not get("secret", sec_name):
        mpath = os.path.join(MEMBERS_DIR, f"{slug}.json")
        manifest = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else {
            "pairingId": m.get("pairingId"), "bankNodeId": slug,
            "bankTenantId": (bic or key) + "-TENANT", "jurisdiction": m.get("jurisdiction")}
        sec = {"apiVersion": "v1", "kind": "Secret",
               "metadata": {"name": sec_name, "namespace": NS,
                            "labels": {"bank": slug, "app": "bank-agent-node"}},
               "type": "Opaque",
               "stringData": {"pairing-manifest.json": json.dumps(manifest, indent=2)}}
        c, o = apply(sec)
        results.append((slug, "secret", c, o))

    # agent-node deployment
    if node_name not in existing:
        d = json.loads(json.dumps(tpl_node))
        md, spec = d["metadata"], d["spec"]
        md["name"] = node_name
        md.pop("namespace", None)
        for k in ("resourceVersion", "uid", "creationTimestamp", "generation", "managedFields", "annotations"):
            md.pop(k, None)
        for k in ("replicas", "readyReplicas", "availableReplicas", "updatedReplicas"):
            d.pop("status", None)
        d.pop("status", None)
        spec["selector"]["matchLabels"]["bank"] = slug
        spec["template"]["metadata"]["labels"]["bank"] = slug
        c0 = spec["template"]["spec"]["containers"][0]
        for e in c0["env"]:
            if e["name"] == "KORENET_EDGE_NODE_ID": e["value"] = f"agent-{slug}"
            if e["name"] == "KORENET_BANK_SLUG": e["value"] = slug
            if e["name"] == "KORENET_BANK_KEY": e["value"] = key
            if e["name"] == "KORENET_BANK_BIC": e["value"] = bic
            if e["name"] == "KORENET_BANK_NAME": e["value"] = slug
            if e["name"] == "BANK_SERVICE_BUS_SUBSCRIPTION": e["value"] = f"{slug}-ledger-sync"
        for v in spec["template"]["spec"].get("volumes", []):
            if v["name"] == "pairing-manifest":
                v["secret"]["secretName"] = sec_name
        c, o = apply(d)
        results.append((slug, "agent-node", c, o))

    # ledger-sync-worker deployment
    if sync_name not in existing:
        d = json.loads(json.dumps(tpl_sync))
        md, spec = d["metadata"], d["spec"]
        md["name"] = sync_name
        md.pop("namespace", None)
        for k in ("resourceVersion", "uid", "creationTimestamp", "generation", "managedFields", "annotations"):
            md.pop(k, None)
        d.pop("status", None)
        if "bank" in spec["selector"].get("matchLabels", {}):
            spec["selector"]["matchLabels"]["bank"] = slug
        spec["template"]["metadata"]["labels"]["bank"] = slug
        c0 = spec["template"]["spec"]["containers"][0]
        for e in c0["env"]:
            if e["name"] == "KORENET_BANK_ID": e["value"] = key
            if e["name"] == "KORENET_BANK_NAME": e["value"] = slug
            if e["name"] == "KORENET_BANK_BIC": e["value"] = bic
            if e["name"] == "KORENET_BANK_SUBSCRIPTION": e["value"] = f"{slug}-ledger-sync"
        c, o = apply(d)
        results.append((slug, "ledger-sync-worker", c, o))

ok = sum(1 for _, _, c, _ in results if c == 0)
print(f"applied {ok}/{len(results)}")
for slug, what, c, o in results:
    if c != 0:
        print("FAIL", slug, what, o[:200])

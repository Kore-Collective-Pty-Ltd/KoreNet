#!/usr/bin/env python3
"""Batch B wiring: split *.bank.korenet.cloud hosts out of shared TLS blocks
into a dedicated block that references the DNS01 wildcard secret
`bank-wildcard-korenet-cloud-tls`. Leaves all non-bank hosts on their existing
secret. Emits, per ingress, the corrected spec.tls JSON to stdout for review,
and writes a merge-patch file per ingress under $TEMP/korenet_audit/batchB_patches.

Read-only against the cluster: this script only computes patches; applying is a
separate explicit kubectl step.
"""
import json
import os
import subprocess
import sys

BANK_SECRET = "bank-wildcard-korenet-cloud-tls"
TARGETS = [
    ("default", "korenet-api"),
    ("korenet", "korenet-akskoreneet-korenet-api"),
    ("korenet", "korenet-api"),
]

KUBECTL = "kubectl"


def is_bank(host: str) -> bool:
    return bool(host) and host.endswith(".bank.korenet.cloud")


def get_ingress(ns: str, name: str) -> dict:
    out = subprocess.run(
        [KUBECTL, "get", "ingress", name, "-n", ns, "-o", "json", "--request-timeout=25s"],
        capture_output=True, text=True,
    )
    if out.returncode != 0:
        raise SystemExit(f"failed to read {ns}/{name}: {out.stderr}")
    return json.loads(out.stdout)


def build_tls(cur_tls: list) -> list:
    """Return new tls list: non-bank hosts kept in place, all bank hosts moved
    to a single dedicated block referencing BANK_SECRET."""
    new_blocks = []
    bank_hosts = []
    for block in cur_tls:
        hosts = block.get("hosts", []) or []
        kept = [h for h in hosts if not is_bank(h)]
        moved = [h for h in hosts if is_bank(h)]
        bank_hosts.extend(moved)
        if kept:
            nb = dict(block)
            nb["hosts"] = kept
            new_blocks.append(nb)
        # if kept empty -> drop block entirely (all its hosts were bank)
    if bank_hosts:
        # de-dup, stable order
        seen = set()
        ordered = [h for h in bank_hosts if not (h in seen or seen.add(h))]
        new_blocks.append({"hosts": ordered, "secretName": BANK_SECRET})
    return new_blocks


def main():
    snap_dir = os.path.join(os.environ.get("TEMP", "."), "korenet_audit", "batchB_snapshots")
    patch_dir = os.path.join(os.environ.get("TEMP", "."), "korenet_audit", "batchB_patches")
    os.makedirs(snap_dir, exist_ok=True)
    os.makedirs(patch_dir, exist_ok=True)

    for ns, name in TARGETS:
        ing = get_ingress(ns, name)
        # snapshot
        snap_path = os.path.join(snap_dir, f"{ns}_{name}.json")
        with open(snap_path, "w", encoding="utf-8") as f:
            json.dump(ing, f, indent=2)
        cur = ing["spec"].get("tls", []) or []
        new = build_tls(cur)
        patch = {"spec": {"tls": new}}
        patch_path = os.path.join(patch_dir, f"{ns}_{name}.json")
        with open(patch_path, "w", encoding="utf-8") as f:
            json.dump(patch, f)
        print(f"=== {ns}/{name} ===")
        print(f"  snapshot: {snap_path}")
        print(f"  patch:    {patch_path}")
        print(f"  OLD tls blocks: {len(cur)}  NEW tls blocks: {len(new)}")
        for b in new:
            sec = b.get("secretName")
            hs = b.get("hosts", [])
            tag = "  <== BANK" if sec == BANK_SECRET else ""
            print(f"    secret={sec} hosts={len(hs)}{tag}")
            if sec == BANK_SECRET:
                for h in hs:
                    print(f"        {h}")


if __name__ == "__main__":
    main()

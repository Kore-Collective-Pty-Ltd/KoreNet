#!/usr/bin/env python3
"""Live-cluster half of the G-P0-003 guard: find running workloads that serve a
fabricated ``HTTP/1.x 200`` health response from a raw socket responder.

Companion to ``Scripts/detect_health_spoof.py`` (which scans repo-tracked
manifests). This scanner queries the cluster read-only (``kubectl get -o json``)
and inspects each container's ``command``/``args`` — raw AND base64-decoded —
for the semantic signature: socket-bind tokens plus an HTTP 200 status line.
Honest fail-closed responders (HTTP 503, the remediation pattern) share the
socket libraries but never claim 200, so they do not match.

Never mutates the cluster. Prints findings and writes a JSON report.
"""
import base64
import json
import re
import subprocess
import sys

# Detection is semantic, not signature-based: a fake health endpoint is a
# container command/args that runs a raw socket responder emitting
# HTTP/1.x 200. Payloads are usually base64, so each command blob is checked
# both raw and base64-decoded. Honest fail-closed responders (HTTP 503, the
# G-P0-003 remediation pattern) do NOT match — they share the socket
# libraries but never claim 200.

_SOCKET_TOKENS = re.compile(
    r"IO::Socket|socket\.socket|SOCK_STREAM|nc -l|SO_REUSEADDR|\.bind\(|listen\(",
    re.IGNORECASE,
)
_FAKE_200 = re.compile(r"HTTP/1\.[01]\s+200[ \r]", re.IGNORECASE)
_B64_BLOB = re.compile(r"[A-Za-z0-9+/]{60,}={0,2}")


def _candidates(blob: str):
    yield blob
    for m in _B64_BLOB.finditer(blob):
        try:
            yield base64.b64decode(m.group(0) + "=" * (-len(m.group(0)) % 4)).decode(
                "utf-8", errors="replace"
            )
        except Exception:
            continue


def _is_fake_200_responder(blob: str) -> bool:
    for candidate in _candidates(blob):
        if _FAKE_200.search(candidate) and _SOCKET_TOKENS.search(candidate):
            return True
    return False


def scan(kind):
    raw = subprocess.run(
        ["kubectl", "get", kind, "-A", "-o", "json", "--request-timeout=60s"],
        capture_output=True, text=True,
    )
    if raw.returncode != 0:
        print(f"  !! {kind} query failed: {raw.stderr.strip()[:200]}")
        return []
    items = json.loads(raw.stdout).get("items", [])
    hits = []
    for i in items:
        spec = i["spec"]["template"]["spec"]
        matched_containers = []
        for c in spec.get("containers", []):
            blob = json.dumps(
                {"command": c.get("command"), "args": c.get("args")}
            )
            if _is_fake_200_responder(blob):
                matched_containers.append(c.get("name", "?"))
        if not matched_containers:
            continue
        c = spec["containers"][0]
        hits.append({
            "kind": kind,
            "ns": i["metadata"]["namespace"],
            "name": i["metadata"]["name"],
            "image": c.get("image", ""),
            "containers": matched_containers,
            "ready": (i.get("status", {}).get("readyReplicas") or 0),
            "desired": (i["spec"].get("replicas") or 0),
            "noProbes": all(
                c.get("livenessProbe") is None and c.get("readinessProbe") is None
                for c in spec.get("containers", [])
            ),
        })
    return hits


all_hits = []
for kind in ("deploy", "statefulset", "daemonset"):
    all_hits += scan(kind)

print(f"=== WORKLOADS SERVING A FAKE 200 HEALTH RESPONSE: {len(all_hits)} ===")
for h in sorted(all_hits, key=lambda x: (x["ns"], x["name"])):
    print(f"  {h['kind']:<12} {h['ns']:<14} {h['name']:<44} "
          f"ready={h['ready']}/{h['desired']} noProbes={h['noProbes']}")
    print(f"      image={h['image']}  containers={h['containers']}")

with open("_health_spoof_report.json", "w", encoding="utf-8") as fh:
    json.dump(all_hits, fh, indent=2)
print(f"\nwrote _health_spoof_report.json ({len(all_hits)} entries)")
sys.exit(0)

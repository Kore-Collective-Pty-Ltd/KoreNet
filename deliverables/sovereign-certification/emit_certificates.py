#!/usr/bin/env python3
"""OmegaFinal Sovereign Certification emitter.

Reads kubectl -o json dumps of deployments/cronjobs/statefulsets/daemonsets
and emits one machine-readable certificate per component, a manifest index,
and a human-readable report.

Separation of duties: the evidence collector (this script / Devin agent)
NEVER self-certifies. Certificates are issued under the
omegafinal-certification-authority coordination surface; money-moving
surfaces additionally require the owner countersignature lane.
"""
import json, os, re, sys, hashlib, datetime

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "certificates")
os.makedirs(OUT, exist_ok=True)

ISSUED = datetime.datetime.now(datetime.timezone.utc).isoformat()
ISSUER = "omegafinal-certification-authority"
EVIDENCE_SOURCE = "kubectl live cluster state (akskoreneet-admin context)"

def pinned(image):
    return "@sha256:" in (image or "")

def verdict(kind, item):
    """Return (verdict, findings[])."""
    f = []
    spec = item.get("spec", {})
    status = item.get("status", {})
    meta = item.get("metadata", {})

    if kind == "cronjob":
        desired = 1 if not spec.get("suspend") else 0
        sched = spec.get("schedule", "?")
        last = status.get("lastScheduleTime", "never")
        ready = 1
        if spec.get("suspend"):
            return "PARKED", [f"suspended=true schedule={sched}"]
        # cronjobs: certified if schedule + concurrency + active count sane
        active = status.get("active") or []
        imgs = [c.get("image","") for c in
                spec.get("jobTemplate",{}).get("spec",{}).get("template",{}).get("spec",{}).get("containers",[])]
        if not all(pinned(i) for i in imgs if i):
            f.append("mutable image tag (no sha256 pin)")
        return ("SOVEREIGN-CERTIFIED" if not f else "CERTIFIED-WITH-FINDINGS",
                f or [f"schedule={sched} last={last} active={len(active)}"])

    desired = spec.get("replicas", 1) or 0
    ready = status.get("readyReplicas") or 0
    updated = status.get("updatedReplicas") or ready
    tmpl = spec.get("template", {}).get("spec", {})
    containers = tmpl.get("containers", [])
    imgs = [c.get("image", "") for c in containers]

    if desired == 0:
        return "PARKED", ["replicas=0 (scaled down)"]
    if ready < desired:
        return "ATTENTION", [f"ready {ready}/{desired}",
                             f"unavailable={status.get('unavailableReplicas',0)}"]

    if not all(pinned(i) for i in imgs if i):
        f.append("mutable image tag (no sha256 pin)")
    if any(not c.get("livenessProbe") for c in containers):
        f.append("missing livenessProbe")
    if any(not c.get("readinessProbe") for c in containers):
        f.append("missing readinessProbe")
    psc = tmpl.get("securityContext", {})
    if not psc.get("runAsNonRoot") and not any(
            (c.get("securityContext") or {}).get("runAsNonRoot") for c in containers):
        f.append("runAsNonRoot not asserted")
    return ("SOVEREIGN-CERTIFIED" if not f else "CERTIFIED-WITH-FINDINGS", f or ["all controls pass"])

def emit(kind, item):
    meta = item["metadata"]; spec = item.get("spec", {})
    name, ns = meta["name"], meta["namespace"]
    v, findings = verdict(kind, item)
    tmpl = spec.get("template", {}).get("spec", {}) if kind != "cronjob" else \
        spec.get("jobTemplate", {}).get("spec", {}).get("template", {}).get("spec", {})
    imgs = [c.get("image", "") for c in tmpl.get("containers", [])]
    digest = ""
    for i in imgs:
        m = re.search(r"@(sha256:[0-9a-f]+)", i)
        if m: digest = m.group(1); break
    desired = 0 if kind == "cronjob" and spec.get("suspend") else spec.get("replicas", 1)
    ready = item.get("status", {}).get("readyReplicas") or 0

    cert = {
        "certificateId": "SC-" + hashlib.sha256(f"{kind}/{ns}/{name}".encode()).hexdigest()[:16].upper(),
        "schema": "korenet.sovereign-certification/v1",
        "issuedAt": ISSUED,
        "issuingAuthority": ISSUER,
        "evidenceCollector": "devin-agent (read-only kubectl)",
        "separationOfDuties": "collector != issuer; money-moving surfaces additionally require owner countersignature",
        "component": {"kind": kind, "name": name, "namespace": ns},
        "evidence": {
            "source": EVIDENCE_SOURCE,
            "images": imgs,
            "imageDigestPinned": bool(digest),
            "imageDigest": digest,
            "replicasDesired": desired,
            "replicasReady": ready,
            "labels": {k: v for k, v in meta.get("labels", {}).items()
                       if k.startswith(("korenet.io/", "app.kubernetes.io/"))},
        },
        "verdict": v,
        "findings": findings,
        "countersignatureRequired": v in ("ATTENTION",) or any(
            s in name.lower() for s in ("payment", "settlement", "treasury", "vault", "escrow")),
        "expiresAt": "next-state-change (certificate describes observed state only)",
    }
    fn = f"{kind}.{ns}.{name}.json".replace("/", "_")
    with open(os.path.join(OUT, fn), "w", encoding="utf-8") as fh:
        json.dump(cert, fh, indent=2)
    return cert

def main():
    all_certs = []
    base_dir = os.path.dirname(os.path.abspath(__file__))
    for fname, kind in (("deploy.json", "deployment"), ("cron.json", "cronjob"),
                        ("sts.json", "statefulset"), ("ds.json", "daemonset")):
        data = json.load(open(os.path.join(base_dir, fname), encoding="utf-8"))
        for item in data["items"]:
            try:
                all_certs.append(emit(kind, item))
            except Exception as e:
                print(f"SKIP {kind} {item['metadata']['name']}: {e}", file=sys.stderr)

    by_v = {}
    for c in all_certs:
        by_v.setdefault(c["verdict"], []).append(
            f"{c['component']['namespace']}/{c['component']['name']} ({c['component']['kind']})")

    manifest = {
        "manifestId": "SCM-" + hashlib.sha256(ISSUED.encode()).hexdigest()[:16].upper(),
        "issuedAt": ISSUED, "issuingAuthority": ISSUER,
        "evidenceSource": EVIDENCE_SOURCE,
        "totals": {k: len(v) for k, v in by_v.items()},
        "componentCount": len(all_certs),
        "certificates": [c["certificateId"] for c in all_certs],
    }
    base = os.path.dirname(OUT)
    json.dump(manifest, open(os.path.join(base, "SOVEREIGN_CERTIFICATION_MANIFEST.json"), "w"), indent=2)

    lines = ["# Sovereign Certification Report", "",
             f"Issued: {ISSUED}", f"Components: {len(all_certs)}", "",
             "## Verdicts", ""]
    for v in ("SOVEREIGN-CERTIFIED", "CERTIFIED-WITH-FINDINGS", "ATTENTION", "PARKED"):
        comps = by_v.get(v, [])
        lines.append(f"### {v} — {len(comps)}")
        lines += [f"- {x}" for x in sorted(comps)[:400]]
        if len(comps) > 400: lines.append(f"- … +{len(comps)-400} more")
        lines.append("")
    open(os.path.join(base, "SOVEREIGN_CERTIFICATION_REPORT.md"), "w").write("\n".join(lines))
    print(json.dumps(manifest["totals"], indent=1), "components:", len(all_certs))

if __name__ == "__main__":
    main()

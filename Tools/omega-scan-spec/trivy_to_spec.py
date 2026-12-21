#!/usr/bin/env python3
"""Convert trivy JSON scan reports into an OmegaEvidenceClient spec.

Completes the scan-to-certification chain: a pipeline scans an image, this
script turns the report into SECURITY_SCAN evidence plus SECURITY_VULNERABILITY
drift for the Omega certification store, and resolution entries when a scan
comes back clean — so drift tracks reality instead of accumulating open.

Drift identity is stable per image repository (tag stripped): re-scans of the
same repository refresh the same open signal rather than stacking duplicates,
and a clean scan resolves exactly the signals its own earlier scans opened.

Usage:
    python trivy_to_spec.py --capability-id OMEGA-17 --image korenet.azurecr.io/korenet-api:1.2.3 \
        --report trivy.json --out spec.json [--scan-uri https://pipeline/run/42] [--max-detail-cves 12]

Exit codes: 0 spec written; 2 input invalid.
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone


def load_vulnerabilities(report_path):
    with open(report_path, "rb") as fh:
        raw = fh.read()
    digest = hashlib.sha256(raw).hexdigest()
    doc = json.loads(raw.decode("utf-8"))
    vulns = []
    for result in doc.get("Results") or []:
        for v in result.get("Vulnerabilities") or []:
            vulns.append({
                "id": v.get("VulnerabilityID", ""),
                "pkg": v.get("PkgName", ""),
                "severity": (v.get("Severity") or "").upper(),
                "fixed": bool(v.get("FixedVersion")),
                "installed": v.get("InstalledVersion", ""),
            })
    return digest, vulns


def stable_source(image):
    # Strip the tag/digest so re-scans of successive builds share one drift
    # identity — the signal is about the image lineage, not one build of it.
    repo = image.split("@")[0]
    if ":" in repo.rsplit("/", 1)[-1]:
        repo = repo.rsplit(":", 1)[0]
    return f"trivy-scan:{repo}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capability-id", required=True)
    ap.add_argument("--image", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scan-uri", default="")
    ap.add_argument("--scan-time", default=datetime.now(timezone.utc).isoformat())
    ap.add_argument("--max-detail-cves", type=int, default=12)
    args = ap.parse_args()

    try:
        digest, vulns = load_vulnerabilities(args.report)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"report unreadable: {exc}", file=sys.stderr)
        return 2

    counts = {}
    for v in vulns:
        counts[v["severity"]] = counts.get(v["severity"], 0) + 1

    criticals = [v for v in vulns if v["severity"] == "CRITICAL"]
    unfixed_criticals = [v for v in criticals if not v["fixed"]]
    source = stable_source(args.image)
    scan_time = args.scan_time

    evidence = {
        "capabilityId": args.capability_id,
        "evidenceType": "SECURITY_SCAN",
        "provenance": "EXTERNAL_PROVIDER",
        "sha256": digest,
        "uri": args.scan_uri or args.report,
        "scope": f"container image {args.image}",
        "producer": source,
        "retentionPolicy": "OMEGA_CERTIFICATION_V1",
        "issuedAt": scan_time,
        "detail": json.dumps({
            "image": args.image,
            "counts": counts,
            "critical": len(criticals),
            "unfixed_critical": len(unfixed_criticals),
        }),
    }

    spec = {"evidence": [evidence], "evaluate": [args.capability_id]}

    if criticals:
        # CRITICAL when any critical CVE has no published fix (no remediation
        # path exists — the exposure simply stands); HIGH when fixes exist —
        # severe but actionable. Detail names the worst offenders.
        severity = "CRITICAL" if unfixed_criticals else "HIGH"
        worst = sorted(criticals, key=lambda v: (v["fixed"], v["id"]))[: args.max_detail_cves]
        listing = "; ".join(
            f"{v['id']} {v['pkg']} {v['installed']}" + ("" if v["fixed"] else " (no fix)")
            for v in worst
        )
        spec["drift"] = [{
            "capabilityId": args.capability_id,
            "signalType": "SECURITY_VULNERABILITY",
            "severity": severity,
            "source": source,
            "detail": (
                f"{len(criticals)} CRITICAL CVE(s) in {args.image} "
                f"({len(unfixed_criticals)} without fix): {listing}"
                + (" ..." if len(criticals) > args.max_detail_cves else "")
            ),
        }]
    else:
        # A clean scan is affirmative evidence too: close whatever this scanner
        # previously opened. Resolution is idempotent server-side.
        spec["resolveDrift"] = [{
            "capabilityId": args.capability_id,
            "signalType": "SECURITY_VULNERABILITY",
            "source": source,
            "resolution": f"scan of {args.image} reports no CRITICAL vulnerabilities",
        }]

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=2)
    print(
        f"spec written: {len(criticals)} critical ({len(unfixed_criticals)} unfixed), "
        f"drift={'report' if criticals else 'resolve'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

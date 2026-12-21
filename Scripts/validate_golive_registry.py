"""Validate the go-live readiness registry against live ingress definitions.

Gap G-P1-007: the readiness registry drifted from reality — entries pointed at
hostnames with no ingress and paths no ingress routes, producing false REDs, and
a mistyped host could be answered by the ``*.korenet.cloud`` wildcard ingress
with korenet-api's health document, producing false GREENs.

This script is the CI-side half of the repair. For every ``controlPlanes``
entry in ``KoreNet.API/Fleet/fleet-sovereign-control-planes.json`` it verifies,
against ingresses fetched read-only from the cluster (``kubectl get ingress -A
-o json``):

* the URL host is claimed by at least one NON-wildcard ingress rule, and
* the URL path is actually routed by a matching rule (Exact / Prefix /
  ImplementationSpecific semantics), and
* the registry's ``verifiedAt`` stamp is not older than ``--max-age-days``.

The wildcard ``*.korenet.cloud`` ingress is deliberately NOT accepted as
coverage: it answers undefined hosts with korenet-api's health document, which
is exactly the false-GREEN trap this check exists to catch. A host served only
by the wildcard is reported ``WILDCARD_ONLY_HOST``.

Read-only. Never mutates the cluster or the registry. Exit 0 clean, 1 on
findings, 2 on operational error — same contract as
``Scripts/detect_cluster_drift.py``.

Offline/test use: ``--ingress-json FILE`` accepts a saved
``kubectl get ingress -A -o json`` payload instead of calling kubectl.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = (
    REPO_ROOT / "KoreNet.API" / "Fleet" / "fleet-sovereign-control-planes.json"
)

#: Hosts under this suffix are only "covered" by the wildcard ingress, which is
#: korenet-api answering for undefined names — never acceptable as proof that a
#: control plane exists.
WILDCARD_HOST = "*.korenet.cloud"


def load_registry(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fetch_live_ingresses() -> list[dict]:
    """Read-only ingress snapshot across all namespaces."""
    result = subprocess.run(
        ["kubectl", "get", "ingress", "-A", "-o", "json", "--request-timeout=60s"],
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "kubectl get ingress failed: "
            + result.stderr.decode("utf-8", "replace").strip()[:200]
        )
    payload = json.loads(result.stdout.decode("utf-8", "replace"))
    return payload.get("items", [])


def iter_rules(items: list[dict]):
    """Yield (host, path, path_type, wildcard) for every ingress rule."""
    for item in items:
        spec = item.get("spec") or {}
        for rule in spec.get("rules") or []:
            host = (rule.get("host") or "").lower()
            if not host:
                continue
            wildcard = host.startswith("*.")
            for path_obj in ((rule.get("http") or {}).get("paths")) or []:
                yield host, path_obj.get("path") or "/", (
                    path_obj.get("pathType") or "Prefix"
                ), wildcard


def path_matches(rule_path: str, rule_type: str, url_path: str) -> bool:
    """Kubernetes ingress path semantics.

    Exact: string equality. Prefix/ImplementationSpecific: element-wise prefix
    on '/'-separated segments (k8s matches on path elements, not raw strings,
    so ``/health`` does NOT prefix-match ``/healthz``).
    """
    if rule_type == "Exact":
        return rule_path == url_path
    rule_parts = [p for p in rule_path.split("/") if p]
    url_parts = [p for p in url_path.split("/") if p]
    if not rule_parts:
        return True  # "/" Prefix covers everything
    return url_parts[: len(rule_parts)] == rule_parts


def check_registry(registry: dict, items: list[dict], max_age_days: int) -> dict:
    findings: list[dict] = []
    rules = list(iter_rules(items))

    planes = registry.get("controlPlanes") or []
    seen_ids: set[str] = set()
    seen_urls: dict[str, str] = {}
    without_expect_body = 0

    for cp in planes:
        cid = cp.get("id") or "<missing-id>"
        url = cp.get("url") or ""
        if cid in seen_ids:
            findings.append({"id": cid, "issue": "DUPLICATE_ID", "detail": ""})
        seen_ids.add(cid)
        if url in seen_urls:
            findings.append(
                {
                    "id": cid,
                    "issue": "DUPLICATE_URL",
                    "detail": f"same url as {seen_urls[url]}",
                }
            )
        seen_urls.setdefault(url, cid)

        parsed = urlparse(url)
        if parsed.scheme != "https":
            findings.append(
                {"id": cid, "issue": "NON_HTTPS_URL", "detail": url}
            )
            continue
        host = (parsed.hostname or "").lower()
        url_path = parsed.path or "/"

        host_rules = [r for r in rules if r[0] == host]
        wildcard_rules = [r for r in rules if r[3] and host.endswith(r[0][2:])]

        if host_rules:
            routed = any(
                path_matches(rp, rt, url_path) for _, rp, rt, _ in host_rules
            )
            if not routed:
                findings.append(
                    {
                        "id": cid,
                        "issue": "PATH_NOT_ROUTED",
                        "detail": f"{host}{url_path} has ingress host rule but no path covers it",
                    }
                )
        elif wildcard_rules:
            findings.append(
                {
                    "id": cid,
                    "issue": "WILDCARD_ONLY_HOST",
                    "detail": f"{host} is served only by the wildcard ingress "
                    "(korenet-api answers for undefined hosts — not proof the plane exists)",
                }
            )
        else:
            findings.append(
                {
                    "id": cid,
                    "issue": "HOST_NO_INGRESS",
                    "detail": f"no non-wildcard ingress claims {host}",
                }
            )

        probeable = (
            cp.get("expectBody")
            or cp.get("clientCertRequired")
            or cp.get("authRequired")
        )
        if not probeable:
            without_expect_body += 1

    verified_at = registry.get("verifiedAt")
    if verified_at:
        try:
            stamp = datetime.fromisoformat(str(verified_at).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            age_days = (datetime.now(timezone.utc) - stamp).days
            if age_days > max_age_days:
                findings.append(
                    {
                        "id": "<registry>",
                        "issue": "STALE_REGISTRY",
                        "detail": f"verifiedAt={verified_at} is {age_days}d old "
                        f"(max {max_age_days}d) — re-verify against the cluster",
                    }
                )
        except ValueError:
            findings.append(
                {
                    "id": "<registry>",
                    "issue": "BAD_VERIFIED_AT",
                    "detail": f"unparseable verifiedAt={verifiedAt!r}",
                }
            )
    else:
        findings.append(
            {
                "id": "<registry>",
                "issue": "MISSING_VERIFIED_AT",
                "detail": "registry carries no verifiedAt stamp; staleness cannot be measured",
            }
        )

    return {
        "registryVersion": registry.get("version"),
        "verifiedAt": verified_at,
        "planesChecked": len(planes),
        "ingressesScanned": len(items),
        "entriesWithoutBodyContract": without_expect_body,
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    parser.add_argument(
        "--ingress-json",
        default=None,
        help="path to a saved 'kubectl get ingress -A -o json' payload "
        "(offline/test); default fetches live via kubectl",
    )
    parser.add_argument(
        "--max-age-days",
        type=int,
        default=45,
        help="verifiedAt older than this many days is STALE_REGISTRY (default 45)",
    )
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    args = parser.parse_args()

    try:
        registry = load_registry(Path(args.registry))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR cannot load registry: {exc}", file=sys.stderr)
        return 2

    try:
        if args.ingress_json:
            payload = json.loads(Path(args.ingress_json).read_text(encoding="utf-8"))
            items = payload.get("items", payload if isinstance(payload, list) else [])
        else:
            items = fetch_live_ingresses()
    except (OSError, json.JSONDecodeError, RuntimeError) as exc:
        print(f"ERROR cannot load ingresses: {exc}", file=sys.stderr)
        return 2

    result = check_registry(registry, items, args.max_age_days)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"  registry   : v{result['registryVersion']} verifiedAt={result['verifiedAt']}")
        print(f"  planes     : {result['planesChecked']} control-plane entr(ies) checked")
        print(f"  ingresses  : {result['ingressesScanned']} live ingress(es) scanned")
        print(f"  advisory   : {result['entriesWithoutBodyContract']} entr(ies) lack an expectBody/clientCert/auth contract")
        print(f"  findings   : {len(result['findings'])}")
        for f in result["findings"]:
            print(f"    {f['issue']:<20} {f['id']:<26} {f['detail']}")
        if not result["findings"]:
            print("  OK - every registry entry has a dedicated live ingress route")

    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())

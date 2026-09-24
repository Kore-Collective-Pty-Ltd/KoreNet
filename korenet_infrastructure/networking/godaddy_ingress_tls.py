# -*- coding: utf-8 -*-
"""GoDaddy wildcard full-chain TLS lint, manifest fix, and ingress health verification."""

from __future__ import annotations

import json
import os
import re
import socket
import ssl
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore

REPO = Path(__file__).resolve().parents[2]
POLICY_PATH = REPO / "config" / "fleet" / "ingress-tls-godaddy.yaml"

CANONICAL_CLOUD = "wildcardcloudcert-fullchain"
CANONICAL_VIP = "wildcardvipcert"

LEGACY_CLOUD_SECRETS = {
    "wildcardcloudcert",
    "wildcard-korenet-cloud-tls",
    "korenet-wildcard-cloud-tls",
    "korenet-api-tls",
    "korenet-api-wildcard-tls",
    "korenet-v13-api-tls",
    "korenetcloud",
    "korenetcloud-tls",
    "korenet-cloud-wildcard",
    "korevault-tls",
    "treasury-tls",
    "koretreasury-tls",
    "cryptohost-korenet-tls",
    "wildcardcloudcert-nfw7x",
    "wildcardcloudcert-wildcard",
    "teams-korenet-cloud-tls",
    "teams-bot-korenet-cloud-tls",
    "koreops-korenet-cloud-tls",
    "korechain-besu-tls",
    "btc-rpc-korenet-cloud-tls",
    "database-service-tls",
    "crm-portal-tls",
    "ncd-portal-tls",
    "auth-dashboard-tls",
    "integrations-tls",
    "monitoring-tls",
    "orchestrator-tls",
    "extensions-tls",
    "validation-tls",
    "paylockx-monitor-tls",
    "transaction-processor-tls",
    "external-integration-tls",
    "vale-bridge-tls",
    "webhook-handler-tls",
    "omniversal-bridge-tls",
    "wildcardbankcert",
    "koreid-deals-tls",
    "wildcardcloudcert-tls",
    "fabric-grpc-tls",
    "ledger-watcher-tls",
}

REQUIRED_ANNOTATIONS = {
    "nginx.ingress.kubernetes.io/ssl-redirect": "true",
    "nginx.ingress.kubernetes.io/force-ssl-redirect": "true",
}

SKIP_PATH_PARTS = (
    "helm-manifests",
    "generated-manifests",
    "rendered",
    "node_modules",
    ".git",
)


@dataclass
class ManifestIssue:
    path: str
    kind: str = ""
    name: str = ""
    issue: str = ""
    line_hint: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "path": self.path,
            "kind": self.kind,
            "name": self.name,
            "issue": self.issue,
            "lineHint": self.line_hint,
        }


@dataclass
class HostVerifyResult:
    host: str
    ok: bool
    https_status: int = 0
    http_redirects_to_https: bool = False
    issuer: str = ""
    tls_verified: bool = False
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "host": self.host,
            "ok": self.ok,
            "httpsStatus": self.https_status,
            "httpRedirectsToHttps": self.http_redirects_to_https,
            "issuer": self.issuer,
            "tlsVerified": self.tls_verified,
            "error": self.error,
        }


def load_policy(path: Optional[Path] = None) -> Dict[str, Any]:
    p = path or POLICY_PATH
    if yaml is None or not p.is_file():
        return {}
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def iter_manifest_files(roots: Optional[List[str]] = None) -> Iterable[Path]:
    policy = load_policy()
    scan_roots = roots or (policy.get("manifestScanRoots") or [])
    seen: set[str] = set()
    for root_name in scan_roots:
        root = REPO / root_name
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.suffix not in (".yaml", ".yml"):
                continue
            if any(part in SKIP_PATH_PARTS for part in path.parts):
                continue
            key = str(path)
            if key not in seen:
                seen.add(key)
                yield path
    for path in REPO.glob("*ingress*.yaml"):
        key = str(path)
        if key not in seen:
            seen.add(key)
            yield path
    for path in REPO.glob("*ingress*.yml"):
        key = str(path)
        if key not in seen:
            seen.add(key)
            yield path
    for name in ("values.yaml", "msteams-only.yaml", "treasury-ingress.yaml"):
        path = REPO / name
        if path.is_file():
            key = str(path)
            if key not in seen:
                seen.add(key)
                yield path


def _load_yaml_docs(text: str) -> List[Dict[str, Any]]:
    if yaml is None:
        return []
    docs: List[Dict[str, Any]] = []
    try:
        for doc in yaml.safe_load_all(text):
            if isinstance(doc, dict):
                docs.append(doc)
    except Exception as exc:
        raise exc
    return docs


def _read_manifest_text(path: Path) -> Tuple[Optional[str], bool]:
    """Return (text, is_utf8). Uses latin-1 fallback for CRLF / legacy-encoded manifests."""
    try:
        return path.read_text(encoding="utf-8"), True
    except UnicodeDecodeError:
        try:
            return path.read_text(encoding="latin-1"), False
        except OSError:
            return None, False


def _regex_lint_ingress_text(text: str, rel: str) -> List[ManifestIssue]:
    issues: List[ManifestIssue] = []
    if re.search(r"secretName:\s*wildcardcloudcert\s*$", text, re.M):
        issues.append(ManifestIssue(path=rel, issue="legacy_tls_secret:wildcardcloudcert"))
    if "cert-manager.io/cluster-issuer" in text and "korenet.cloud" in text:
        issues.append(ManifestIssue(path=rel, issue="cert_manager_on_korenet_cloud"))
    for legacy in LEGACY_CLOUD_SECRETS:
        if re.search(rf"secretName:\s*{re.escape(legacy)}\s*$", text, re.M):
            issues.append(ManifestIssue(path=rel, issue=f"legacy_tls_secret:{legacy}"))
    return issues


def lint_manifest(path: Path) -> List[ManifestIssue]:
    issues: List[ManifestIssue] = []
    try:
        rel = str(path.relative_to(REPO))
    except ValueError:
        rel = str(path)
    text, is_utf8 = _read_manifest_text(path)
    if text is None:
        return [ManifestIssue(path=rel, issue="unreadable_file")]

    if not is_utf8 and "kind: Ingress" not in text:
        if not re.search(r"secretName:\s*wildcardcloudcert\s*$", text, re.M):
            for legacy in LEGACY_CLOUD_SECRETS:
                if re.search(rf"secretName:\s*{re.escape(legacy)}\s*$", text, re.M):
                    return _regex_lint_ingress_text(text, rel)
            return []

    if "kind: Ingress" not in text and "kind: Ingress\n" not in text:
        if re.search(r"secretName:\s*wildcardcloudcert\s*$", text, re.M):
            issues.append(
                ManifestIssue(
                    path=rel,
                    issue="legacy_tls_secret_outside_ingress",
                    line_hint="wildcardcloudcert",
                )
            )
        return issues

    if "{{" in text or "{%" in text:
        return _regex_lint_ingress_text(text, rel)

    try:
        docs = _load_yaml_docs(text)
    except Exception:
        return _regex_lint_ingress_text(text, rel)

    for doc in docs:
        if doc.get("kind") != "Ingress":
            continue
        meta = doc.get("metadata") or {}
        name = str(meta.get("name") or "")
        annotations = meta.get("annotations") or {}
        if annotations.get("cert-manager.io/cluster-issuer"):
            hosts = []
            for rule in (doc.get("spec") or {}).get("rules") or []:
                h = rule.get("host")
                if h:
                    hosts.append(str(h))
            for tls in (doc.get("spec") or {}).get("tls") or []:
                for h in tls.get("hosts") or []:
                    hosts.append(str(h))
            if any("korenet.cloud" in h for h in hosts):
                issues.append(
                    ManifestIssue(
                        path=rel,
                        kind="Ingress",
                        name=name,
                        issue="cert_manager_on_korenet_cloud",
                    )
                )
        for tls in (doc.get("spec") or {}).get("tls") or []:
            secret = str(tls.get("secretName") or "")
            hosts = [str(h) for h in (tls.get("hosts") or [])]
            if secret in LEGACY_CLOUD_SECRETS or secret == "wildcardcloudcert":
                issues.append(
                    ManifestIssue(
                        path=rel,
                        kind="Ingress",
                        name=name,
                        issue=f"legacy_tls_secret:{secret}",
                    )
                )
            elif secret and secret not in (CANONICAL_CLOUD, CANONICAL_VIP):
                if any(".korenet.vip" in h for h in hosts) and secret == CANONICAL_VIP:
                    continue
                if secret == CANONICAL_CLOUD:
                    continue
                # Dedicated per-app secrets are allowed when explicitly locked.
                locked = meta.get("annotations", {}).get("korenet.io/tls-secret-locked")
                if locked:
                    continue
                if any(".korenet.cloud" in h or h.endswith("korenet.cloud") for h in hosts):
                    issues.append(
                        ManifestIssue(
                            path=rel,
                            kind="Ingress",
                            name=name,
                            issue=f"non_canonical_tls_secret:{secret}",
                        )
                    )
        for key, expected in REQUIRED_ANNOTATIONS.items():
            if annotations.get(key) != expected and annotations.get(key) is not None:
                if key in text:
                    issues.append(
                        ManifestIssue(
                            path=rel,
                            kind="Ingress",
                            name=name,
                            issue=f"missing_or_wrong_annotation:{key}",
                        )
                    )
    return issues


def fix_manifest_text(text: str) -> Tuple[str, int]:
    """Return (new_text, change_count)."""
    original = text
    # Replace legacy cloud secret names (not already fullchain/vip).
    for legacy in sorted(LEGACY_CLOUD_SECRETS | {"wildcardcloudcert"}, key=len, reverse=True):
        text = re.sub(
            rf"(\ssecretName:\s*){re.escape(legacy)}\s*$",
            rf"\1{CANONICAL_CLOUD}",
            text,
            flags=re.M,
        )
        text = re.sub(
            rf"(-\s*secretName:\s*){re.escape(legacy)}\s*$",
            rf"\1{CANONICAL_CLOUD}",
            text,
            flags=re.M,
        )
    # Strip cert-manager issuer on ingress manifests (cluster script handles live objects).
    text = re.sub(
        r"^\s*cert-manager\.io/cluster-issuer:.*\n",
        "",
        text,
        flags=re.M,
    )
    # Ensure ssl-redirect annotations when ingress block exists without them.
    if "kind: Ingress" in text:
        if "nginx.ingress.kubernetes.io/ssl-redirect" not in text:
            text = text.replace(
                "annotations:",
                'annotations:\n    nginx.ingress.kubernetes.io/ssl-redirect: "true"\n'
                '    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"',
                1,
            )
    changes = 0 if text == original else 1
    return text, changes


def fix_manifest_file(path: Path) -> bool:
    text, _ = _read_manifest_text(path)
    if text is None:
        return False
    new_text, changed = fix_manifest_text(text)
    if changed:
        path.write_text(new_text, encoding="utf-8")
        return True
    return False


def lint_all_manifests(roots: Optional[List[str]] = None) -> Dict[str, Any]:
    all_issues: List[ManifestIssue] = []
    for path in iter_manifest_files(roots):
        all_issues.extend(lint_manifest(path))
    return {
        "ok": len(all_issues) == 0,
        "issueCount": len(all_issues),
        "issues": [i.to_dict() for i in all_issues[:200]],
        "truncated": len(all_issues) > 200,
    }


def fix_all_manifests(roots: Optional[List[str]] = None) -> Dict[str, Any]:
    fixed: List[str] = []
    for path in iter_manifest_files(roots):
        if fix_manifest_file(path):
            fixed.append(str(path.relative_to(REPO)))
    post = lint_all_manifests(roots)
    return {
        "fixedCount": len(fixed),
        "fixedFiles": fixed[:100],
        "truncated": len(fixed) > 100,
        "remainingIssues": post["issueCount"],
        "ok": post["ok"],
    }


def _https_probe(host: str, timeout: float = 12.0) -> HostVerifyResult:
    result = HostVerifyResult(host=host, ok=False)
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
                issuer = dict(x[0] for x in cert.get("issuer", ()))
                result.issuer = issuer.get("organizationName") or issuer.get("commonName") or ""
                result.tls_verified = True
    except Exception as exc:
        result.error = f"tls: {exc}"
        return result

    req = urllib.request.Request(f"https://{host}/", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result.https_status = resp.status
    except urllib.error.HTTPError as exc:
        result.https_status = exc.code
    except Exception as exc:
        result.error = f"https: {exc}"
        return result

    try:
        http_req = urllib.request.Request(f"http://{host}/", method="GET")
        with urllib.request.urlopen(http_req, timeout=timeout) as resp:
            result.http_redirects_to_https = resp.geturl().startswith("https://")
    except urllib.error.HTTPError as exc:
        result.http_redirects_to_https = exc.code in (301, 302, 307, 308)
    except Exception:
        result.http_redirects_to_https = False

    policy = load_policy()
    issuer_ok = any(
        sub.lower() in (result.issuer or "").lower()
        for sub in (policy.get("expectedIssuerSubstrings") or ["Go Daddy", "GoDaddy"])
    )
    http_ok = result.https_status < 500
    result.ok = result.tls_verified and issuer_ok and http_ok
    if not issuer_ok and not result.error:
        result.error = f"unexpected issuer: {result.issuer or 'unknown'}"
    return result


def verify_hosts(hosts: Optional[List[str]] = None) -> Dict[str, Any]:
    policy = load_policy()
    host_list = hosts or (policy.get("verifyHosts") or [])
    results = [_https_probe(h) for h in host_list]
    ok_count = sum(1 for r in results if r.ok)
    return {
        "ok": ok_count == len(results) and len(results) > 0,
        "verified": ok_count,
        "total": len(results),
        "results": [r.to_dict() for r in results],
    }


def run_cluster_remediation(
    *,
    dry_run: bool = False,
    skip_fetch: bool = False,
) -> Dict[str, Any]:
    """Invoke existing Infrastructure bash scripts when kubectl/az available."""
    steps: List[Dict[str, Any]] = []
    policy = load_policy()
    scripts = policy.get("clusterScripts") or {}

    def _run(label: str, rel_path: str, env: Optional[Dict[str, str]] = None) -> bool:
        script = REPO / rel_path
        if not script.is_file():
            steps.append({"step": label, "ok": False, "error": f"missing {rel_path}"})
            return False
        if dry_run:
            steps.append({"step": label, "ok": True, "dryRun": True, "script": rel_path})
            return True
        env_full = {**os.environ, **(env or {})}
        proc = subprocess.run(
            ["bash", str(script)],
            cwd=str(REPO),
            env=env_full,
            capture_output=True,
            text=True,
            check=False,
            timeout=1800,
        )
        ok = proc.returncode == 0
        steps.append(
            {
                "step": label,
                "ok": ok,
                "exitCode": proc.returncode,
                "stderrTail": (proc.stderr or "")[-1500:],
            }
        )
        return ok

    kubectl_ok = subprocess.run(["kubectl", "cluster-info"], capture_output=True, check=False).returncode == 0
    if not kubectl_ok:
        return {
            "ok": False,
            "skipped": True,
            "reason": "kubectl not connected",
            "steps": steps,
        }

    if not skip_fetch:
        _run("fetch_godaddy_tls", scripts.get("fetch", ""))
    _run("sync_fullchain_secrets", scripts.get("sync", ""))
    _run("strip_cert_manager", scripts.get("stripCertManager", ""))
    _run("patch_ingress_tls", scripts.get("patchIngresses", ""), env={"DRY_RUN": "0"})

    ok = all(s.get("ok") for s in steps if not s.get("dryRun"))
    return {"ok": ok, "steps": steps}


def ensure_godaddy_wildcard_ingress_tls(
    *,
    fix_manifests: bool = False,
    apply_cluster: bool = False,
    verify: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    report: Dict[str, Any] = {
        "policy": str(POLICY_PATH.relative_to(REPO)),
        "canonicalCloudSecret": CANONICAL_CLOUD,
        "canonicalVipSecret": CANONICAL_VIP,
    }
    if fix_manifests:
        report["manifestFix"] = fix_all_manifests() if not dry_run else {"dryRun": True}
    report["manifestLint"] = lint_all_manifests()
    if apply_cluster:
        report["cluster"] = run_cluster_remediation(dry_run=dry_run)
    if verify:
        report["hostVerify"] = verify_hosts()
    report["ok"] = not any(
        str(i.get("issue", "")).startswith(
            ("legacy_tls_secret", "cert_manager_on_korenet_cloud", "legacy_tls_secret_outside_ingress")
        )
        for i in report["manifestLint"].get("issues", [])
    )
    if verify and report.get("hostVerify"):
        report["ok"] = report["ok"] and report["hostVerify"].get("ok", False)
    if apply_cluster and report.get("cluster") and not report["cluster"].get("skipped"):
        report["ok"] = report["ok"] and report["cluster"].get("ok", False)
    return report

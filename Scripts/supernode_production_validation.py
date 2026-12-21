#!/usr/bin/env python3
"""OMEGA777 Workstream L: read-only production validation harness.

Builds the end-to-end validation, security verification and institutional
acceptance evidence pack that feeds the Part XXI certification matrix
(Scripts/build_supernode_certification_matrix.py). It never certifies
anything itself: a node is production-certified only when the matrix, which
is computed from registry evidence, says CERTIFIED.

Read-only by construction:
  * live probes are HTTPS GET only, to hosts declared in the SuperNode
    registry, with no credentials, cookies or redirects followed;
  * nothing is written to the registry, Azure, AKS, SQL, ledgers or vaults;
  * institutional acceptance is external: without bank/operator-authored
    PRODUCTION_ACCEPTANCE evidence in the registry it is reported BLOCKED
    with its owner, never PASS.

  python Scripts/supernode_production_validation.py            # static report
  python Scripts/supernode_production_validation.py --live     # + public probes
  python Scripts/supernode_production_validation.py --live --write-pack
  python Scripts/supernode_production_validation.py --candidate-evidence
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import importlib.util
import json
import re
import socket
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


matrix_gen = _load_module(
    "build_supernode_certification_matrix",
    ROOT / "Scripts" / "build_supernode_certification_matrix.py",
)
registry_validator = matrix_gen.registry_validator

EVIDENCE_DIR = ROOT / "docs" / "omegafinal" / "evidence" / "production-validation"
PACK_DIR = ROOT / "docs" / "omegafinal"
SCHEMA = "korenet.supernode-production-validation/v1"
LIVE_SCHEMA = "korenet.supernode-live-probes/v1"
USER_AGENT = "korenet-production-validation/1 (read-only GET; OMEGA777 Workstream L)"
PROBE_PATHS = ("/health", "/healthz", "/")
CONTROL_LABEL = "zz-production-validation-control"
MAX_BODY = 65536
MIN_TLS = ("TLSv1.2", "TLSv1.3")
CERT_MIN_DAYS = 14
GOVERNANCE_MARKER = "<!-- korenet:governance:v"

PASS, FAIL, BLOCKED, NOT_RUN, NA = "PASS", "FAIL", "BLOCKED", "NOT_RUN", "N/A"
OK, CATCH_ALL, FAILED = "OK", "CATCH_ALL", "FAILED"
OWNER = "Kore Collective operator (Bryan Maiden)"

SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\."),
    re.compile(
        r"(?i)\b(password|passwd|secret|client_secret|api[_-]?key|token)['\"]?\s*[:=]\s*['\"]?[A-Za-z0-9+/_\-]{16,}"
    ),
    re.compile(r"(?i)AccountKey=[A-Za-z0-9+/=]{20,}"),
)

Fetcher = Callable[[str, str], dict]


# ------------------------------------------------------------------ live probes
def _cert_not_after(cert: dict) -> str | None:
    raw = (cert or {}).get("notAfter")
    if not raw:
        return None
    parsed = datetime.strptime(raw, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def https_get(host: str, path: str, timeout: float = 10.0) -> dict:
    """One verified HTTPS GET. Never follows redirects or sends credentials."""
    ctx = ssl.create_default_context()
    result: dict = {"path": path}
    try:
        conn = http.client.HTTPSConnection(host, 443, timeout=timeout, context=ctx)
        conn.request("GET", path, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
        # Read TLS state before getresponse(): it drops conn.sock on Connection: close.
        sock = conn.sock
        tls_version = sock.version() if sock else None
        cert = sock.getpeercert() if sock else {}
        resp = conn.getresponse()
        body = resp.read(MAX_BODY)
        result.update(
            status=resp.status,
            bodySha256=hashlib.sha256(body).hexdigest(),
            tlsVersion=tls_version,
            certNotAfter=_cert_not_after(cert),
            certIssuer=_issuer(cert),
            hostnameVerified=True,
        )
        conn.close()
    except ssl.SSLCertVerificationError as exc:
        result.update(status=None, error=f"tls-verify: {exc.verify_message}")
        result["hostnameVerified"] = False
    except (OSError, http.client.HTTPException, socket.timeout) as exc:
        result.update(status=None, error=f"{type(exc).__name__}: {exc}"[:200])
    return result


def _issuer(cert: dict) -> str | None:
    for rdn in (cert or {}).get("issuer", ()):
        for key, value in rdn:
            if key in ("organizationName", "commonName"):
                return value
    return None


def registry_hosts(registry: dict) -> dict[str, str]:
    hosts: dict[str, str] = {}
    for node in registry.get("nodes") or []:
        for host in [node.get("host"), *(node.get("aliases") or [])]:
            if host:
                hosts[host] = node["id"]
    return hosts


def control_host(hosts: list[str]) -> str:
    domains = sorted({h.split(".", 1)[1] for h in hosts if "." in h})
    return f"{CONTROL_LABEL}.{domains[0]}" if domains else ""


def run_live_probes(
    registry: dict, fetch: Fetcher = https_get, now: datetime | None = None
) -> dict:
    now = now or datetime.now(timezone.utc)
    hosts = registry_hosts(registry)
    control = control_host(list(hosts))
    targets = ([control] if control else []) + sorted(hosts)
    probes = []
    for host in targets:
        for path in PROBE_PATHS:
            probes.append({"host": host, **fetch(host, path)})
    return {
        "schema": LIVE_SCHEMA,
        "observedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "observer": "Scripts/supernode_production_validation.py --live",
        "method": "HTTPS GET only, no credentials, redirects not followed",
        "controlHost": control,
        "probes": probes,
    }


def classify_host(live: dict, host: str) -> dict:
    by_path = {p["path"]: p for p in live["probes"] if p["host"] == host}
    control = {p["path"]: p for p in live["probes"] if p["host"] == live["controlHost"]}
    ok_paths = []
    for path, p in sorted(by_path.items()):
        status = p.get("status")
        if status is None or not 200 <= status < 300:
            continue
        c = control.get(path) or {}
        if c.get("status") == status and c.get("bodySha256") == p.get("bodySha256"):
            continue
        ok_paths.append(path)
    statuses = ", ".join(
        f"{path} {p.get('status') or p.get('error', 'no response')}"
        for path, p in sorted(by_path.items())
    )
    same_as_control = bool(by_path) and all(
        p.get("status") is not None
        and (control.get(path) or {}).get("status") == p.get("status")
        for path, p in by_path.items()
    )
    if ok_paths:
        verdict = OK
    elif same_as_control:
        verdict = CATCH_ALL
    else:
        verdict = FAILED
    signature = tuple(
        (path, by_path[path].get("status"), by_path[path].get("bodySha256"))
        for path in sorted(by_path)
    )
    same_as = sorted(
        other
        for other in {p["host"] for p in live["probes"]}
        if other not in (host, live["controlHost"])
        and tuple(
            (q["path"], q.get("status"), q.get("bodySha256"))
            for q in sorted(
                (q for q in live["probes"] if q["host"] == other),
                key=lambda q: q["path"],
            )
        )
        == signature
    )
    return {
        "verdict": verdict,
        "okPaths": ok_paths,
        "statuses": statuses,
        "sameResponsesAs": same_as,
    }


def _tls_check(live: dict, host: str) -> dict:
    probes = [p for p in live["probes"] if p["host"] == host]
    verified = [p for p in probes if p.get("tlsVersion")]
    if not verified:
        errors = sorted({p.get("error", "no response") for p in probes})
        verdict = FAIL if any("tls-verify" in e for e in errors) else NOT_RUN
        return {"check": "SEC-TLS", "result": verdict, "detail": "; ".join(errors)}
    p = verified[0]
    observed = datetime.strptime(live["observedAt"], "%Y-%m-%dT%H:%M:%SZ")
    problems = []
    if p["tlsVersion"] not in MIN_TLS:
        problems.append(f"{p['tlsVersion']} below TLSv1.2")
    days = None
    if p.get("certNotAfter"):
        expiry = datetime.strptime(p["certNotAfter"], "%Y-%m-%dT%H:%M:%SZ")
        days = (expiry - observed).days
        if days < CERT_MIN_DAYS:
            problems.append(f"certificate expires in {days} days")
    detail = (
        f"{p['tlsVersion']}, chain + hostname verified, issuer {p.get('certIssuer')}, "
        f"notAfter {p.get('certNotAfter')} ({days} days)"
    )
    return {
        "check": "SEC-TLS",
        "result": FAIL if problems else PASS,
        "detail": "; ".join(problems) if problems else detail,
    }


# --------------------------------------------------------------- static checks
def _governance_check(node: dict, root: Path) -> dict | None:
    agent = node.get("agent")
    if not agent:
        return None
    path = root / agent
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    ok = GOVERNANCE_MARKER in text and "fail closed" in text.lower()
    return {
        "check": "SEC-GOVERNANCE-EMBEDDED",
        "result": PASS if ok else FAIL,
        "detail": f"{agent} {'embeds' if ok else 'does not embed'} the owner governance block (AGENTS.md: governance must travel with the agent)",
    }


def _financial_check(node: dict) -> dict:
    caps = node.get("capabilities") or {}
    held = sorted(
        f"{c}={caps[c]}"
        for c in registry_validator.FINANCIAL_CAPS & caps.keys()
        if caps[c] != "NONE"
    )
    bad = [
        h
        for h in held
        if h.split("=")[0] in ("paymentInitiation", "fundMovement")
        or node.get("category") == "AI_FEDERATION"
        or h.endswith("=READ")
    ]
    return {
        "check": "SEC-FINANCIAL-CAPS",
        "result": FAIL if bad else PASS,
        "detail": (
            "violations: " + ", ".join(bad)
            if bad
            else (
                "only gated financial capabilities: " + ", ".join(held)
                if held
                else "no financial capability"
            )
        ),
    }


def _write_gate_check(node: dict, registry: dict) -> dict | None:
    gated = sorted(
        c for c, v in (node.get("capabilities") or {}).items() if v == "WRITE_GATED"
    )
    if not gated:
        return None
    gate = registry.get("writeGate")
    return {
        "check": "SEC-WRITE-GATE",
        "result": PASS if gate else FAIL,
        "detail": f"{', '.join(gated)} routed through {gate or 'NO DECLARED GATE'}",
    }


def _secret_check(node: dict) -> dict:
    text = json.dumps(node, sort_keys=True, ensure_ascii=False)
    hits = [p.pattern[:24] for p in SECRET_PATTERNS if p.search(text)]
    return {
        "check": "SEC-NO-INLINE-SECRETS",
        "result": FAIL if hits else PASS,
        "detail": (
            "inline secret pattern found" if hits else "no inline credential material"
        ),
    }


def _identity_check(node: dict) -> dict | None:
    if node.get("hosting") != "EXTERNAL_OPERATOR":
        return None
    ext = node.get("externalIdentity") or {}
    verified = ext.get("verified") is True
    return {
        "check": "SEC-EXTERNAL-IDENTITY",
        "result": PASS if verified else BLOCKED,
        "detail": (
            f"verified ({ext.get('evidenceRef')})"
            if verified
            else f"NOT VERIFIED (level {ext.get('level', 0)}); no external identity is assumed"
        ),
    }


def _registry_blocker_owner(node: dict) -> str | None:
    blockers = node.get("blockers") or []
    return blockers[0]["owner"] if blockers else None


def institutional_acceptance(node: dict) -> dict:
    """Acceptance is external evidence. It is never inferred from probes."""
    kinds_bank = matrix_gen._kinds(node, "BANK")
    kinds_op = matrix_gen._kinds(node, "OPERATOR")
    hosting, category = node.get("hosting"), node.get("category")
    if category == "INSTITUTIONAL":
        have = {"INSTITUTION_AGREEMENT", "PRODUCTION_ACCEPTANCE"} <= kinds_bank
        owner = _registry_blocker_owner(node) or node["displayName"]
        requirement = (
            "Bank-authored INSTITUTION_AGREEMENT and PRODUCTION_ACCEPTANCE "
            "evidence recorded in the SuperNode registry"
        )
    elif hosting == "EXTERNAL_OPERATOR":
        verified = (node.get("externalIdentity") or {}).get("verified") is True
        have = verified and "PRODUCTION_ACCEPTANCE" in kinds_op
        owner = _registry_blocker_owner(node) or node.get("operator") or "UNKNOWN"
        requirement = (
            "Verified external identity plus operator-authored PRODUCTION_ACCEPTANCE "
            "for the federation handshake"
        )
    else:
        have = "PRODUCTION_ACCEPTANCE" in kinds_op
        owner = OWNER
        requirement = (
            "Operator-authored PRODUCTION_ACCEPTANCE (signed operational acceptance) "
            "recorded in the SuperNode registry"
        )
    return {
        "status": PASS if have else BLOCKED,
        "owner": None if have else owner,
        "requirement": None if have else requirement,
    }


# ------------------------------------------------------------------- evaluation
def evaluate_node(
    node: dict, registry: dict, matrix_row: dict, live: dict | None, root: Path
) -> dict:
    security = [
        c
        for c in (
            _financial_check(node),
            _write_gate_check(node, registry),
            _secret_check(node),
            _governance_check(node, root),
            _identity_check(node),
        )
        if c
    ]
    host = node.get("host")
    e2e: dict
    drift = None
    if not host:
        if node.get("category") == "INSTITUTIONAL":
            why = "bank channel is outbound from KoreNet; validated only by bank-authored or connector evidence"
        elif node.get("hosting") == "EXTERNAL_OPERATOR":
            why = "no verified external endpoint declared; blocked on external identity"
        else:
            why = "no public host declared; needs in-cluster validation evidence"
        e2e = {"result": NA, "detail": why}
    elif live is None:
        e2e = {"result": NOT_RUN, "detail": "no live probe evidence supplied"}
        security.append(
            {"check": "SEC-TLS", "result": NOT_RUN, "detail": "no live probe evidence"}
        )
    else:
        hosts = [host, *(node.get("aliases") or [])]
        classes = {h: classify_host(live, h) for h in hosts}
        primary = classes[host]
        e2e = {
            "result": PASS if primary["verdict"] == OK else FAIL,
            "verdict": primary["verdict"],
            "detail": f"public reachability only (not functional acceptance): {primary['statuses']}"
            + (
                f"; responses identical to {', '.join(primary['sameResponsesAs'])}"
                if primary["sameResponsesAs"]
                else ""
            ),
            "hosts": classes,
        }
        security.append(_tls_check(live, host))
        status = node.get("status")
        if status == "LIVE_HTTP" and primary["verdict"] != OK:
            drift = f"registry says LIVE_HTTP but live probe is {primary['verdict']}"
        elif (
            status in {"UNCLAIMED", "DEGRADED", "NOT_FOUND"}
            and primary["verdict"] == OK
        ):
            drift = f"registry says {status} but {host} now answers {primary['okPaths']} distinctly from the control host"
    return {
        "id": node["id"],
        "displayName": node["displayName"],
        "category": node["category"],
        "hosting": node["hosting"],
        "registryStatus": node["status"],
        "endToEnd": e2e,
        "security": security,
        "institutionalAcceptance": institutional_acceptance(node),
        "certification": matrix_row["certification"],
        "outstandingDimensions": matrix_row["outstandingDimensions"],
        "registryDrift": drift,
    }


def build_report(registry: dict, live: dict | None = None, root: Path = ROOT) -> dict:
    errors = registry_validator.validate(registry, root)
    checks = [
        {
            "check": "REGISTRY-VALID",
            "result": PASS if not errors else FAIL,
            "detail": "; ".join(errors) or "registry passes the fail-closed validator",
        }
    ]
    if errors:
        return {
            "schema": SCHEMA,
            "registryValid": False,
            "liveEvidenceObservedAt": live["observedAt"] if live else None,
            "verdict": "NOT_PRODUCTION_CERTIFIED",
            "summary": {"nodes": 0},
            "checks": checks,
            "hardFailures": checks,
            "nodes": [],
            "acceptanceBlockers": [],
        }
    matrix = matrix_gen.build(registry)
    committed = matrix_gen.JSON_OUT
    current = (
        committed.exists()
        and json.loads(committed.read_text(encoding="utf-8")) == matrix
    )
    checks.append(
        {
            "check": "MATRIX-CURRENT",
            "result": PASS if current else FAIL,
            "detail": f"{committed.relative_to(ROOT)} {'matches' if current else 'is stale against'} the registry",
        }
    )
    if live is not None:
        unknown = sorted(
            {p["host"] for p in live["probes"]}
            - set(registry_hosts(registry))
            - {live.get("controlHost")}
        )
        get_only = live.get("method", "").startswith("HTTPS GET only")
        checks.append(
            {
                "check": "LIVE-PROBE-SCOPE",
                "result": PASS if get_only and not unknown else FAIL,
                "detail": (
                    f"GET-only probes of registry hosts, observed {live['observedAt']}"
                    if get_only and not unknown
                    else f"out-of-scope probes: {unknown or live.get('method')}"
                ),
            }
        )
    rows = {r["id"]: r for r in matrix["nodes"]}
    nodes = [
        evaluate_node(n, registry, rows[n["id"]], live, root) for n in registry["nodes"]
    ]
    blockers = [
        {
            "node": n["id"],
            "owner": n["institutionalAcceptance"]["owner"],
            "requirement": n["institutionalAcceptance"]["requirement"],
        }
        for n in nodes
        if n["institutionalAcceptance"]["status"] == BLOCKED
    ]
    hard_fail = [c for c in checks if c["result"] == FAIL] + [
        {"node": n["id"], **c}
        for n in nodes
        for c in n["security"]
        if c["result"] == FAIL and c["check"] != "SEC-TLS"
    ]
    all_certified = all(n["certification"] == "CERTIFIED" for n in nodes)
    verdict = (
        "PRODUCTION_CERTIFIED"
        if all_certified and not hard_fail and not blockers
        else "NOT_PRODUCTION_CERTIFIED"
    )

    def count(values):
        out: dict[str, int] = {}
        for v in values:
            out[v] = out.get(v, 0) + 1
        return dict(sorted(out.items()))

    return {
        "schema": SCHEMA,
        "registry": "config/supernodes/supernode-registry.v1.yaml",
        "matrix": str(committed.relative_to(ROOT)),
        "liveEvidenceObservedAt": live["observedAt"] if live else None,
        "verdict": verdict,
        "summary": {
            "nodes": len(nodes),
            "certification": count(n["certification"] for n in nodes),
            "endToEnd": count(n["endToEnd"]["result"] for n in nodes),
            "institutionalAcceptance": count(
                n["institutionalAcceptance"]["status"] for n in nodes
            ),
            "securityFailures": len(
                [c for n in nodes for c in n["security"] if c["result"] == FAIL]
            ),
            "registryDrift": len([n for n in nodes if n["registryDrift"]]),
        },
        "checks": checks,
        "hardFailures": hard_fail,
        "nodes": nodes,
        "acceptanceBlockers": blockers,
    }


def candidate_evidence(report: dict) -> list[dict]:
    """Registry evidence entries the owning workstream may record after review."""
    out = []
    for n in report["nodes"]:
        e2e = n["endToEnd"]
        if e2e.get("verdict") not in (OK, FAILED, CATCH_ALL):
            continue
        out.append(
            {
                "node": n["id"],
                "evidence": {
                    "kind": "HTTP_PROBE",
                    "authority": "PUBLIC_PROBE",
                    "result": OK if e2e["verdict"] == OK else FAILED,
                    "ref": f"production-validation {report['liveEvidenceObservedAt']}: {e2e['detail'].split(': ', 1)[1]}",
                },
            }
        )
    return out


# --------------------------------------------------------------------- rendering
def _cell(text) -> str:
    return str(text if text is not None else "").replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"# OMEGA777 Workstream L: production validation evidence pack ({(report['liveEvidenceObservedAt'] or 'static')[:10]})",
        "",
        "Generated by `Scripts/supernode_production_validation.py` from the SuperNode",
        "registry, the Part XXI certification matrix and the live probe evidence in",
        "`docs/omegafinal/evidence/production-validation/`. Do not edit by hand.",
        "",
        "Public probes are HTTPS GET only, without credentials, and prove public",
        "reachability and TLS posture only, not functional or institutional",
        "acceptance. Institutional acceptance is external evidence: it is `BLOCKED`",
        "with its owner until bank- or operator-authored evidence is in the registry.",
        "",
        f"**Verdict:** `{report['verdict']}`",
        "",
        f"**Live evidence observed:** {report['liveEvidenceObservedAt'] or 'none (static run)'}",
        "",
        "| Measure | Counts |",
        "|---|---|",
    ]
    for key in ("certification", "endToEnd", "institutionalAcceptance"):
        lines.append(
            f"| {key} | " + ", ".join(f"{k}: {v}" for k, v in s[key].items()) + " |"
        )
    lines += [
        f"| securityFailures | {s['securityFailures']} |",
        f"| registryDrift | {s['registryDrift']} |",
        "",
        "## Harness checks",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    lines += [
        f"| {c['check']} | {c['result']} | {_cell(c['detail'])} |"
        for c in report["checks"]
    ]
    lines += [
        "",
        "## End-to-end validation (public surface)",
        "",
        "| Node | Registry status | Result | Detail | Registry drift |",
        "|---|---|---|---|---|",
    ]
    for n in report["nodes"]:
        e = n["endToEnd"]
        lines.append(
            f"| {n['id']} | {n['registryStatus']} | {e.get('verdict', e['result'])} | {_cell(e['detail'])} | {_cell(n['registryDrift'] or '')} |"
        )
    lines += [
        "",
        "## Security verification",
        "",
        "| Node | Check | Result | Detail |",
        "|---|---|---|---|",
    ]
    for n in report["nodes"]:
        for c in n["security"]:
            lines.append(
                f"| {n['id']} | {c['check']} | {c['result']} | {_cell(c['detail'])} |"
            )
    lines += [
        "",
        "## Certification gate (from the Part XXI matrix)",
        "",
        "| Node | Certification | Outstanding dimensions |",
        "|---|---|---|",
    ]
    for n in report["nodes"]:
        lines.append(
            f"| {n['id']} | {n['certification']} | {', '.join(n['outstandingDimensions'])} |"
        )
    lines += [
        "",
        "## Institutional and operational acceptance blockers",
        "",
        "| Node | Owner | Outstanding requirement |",
        "|---|---|---|",
    ]
    lines += [
        f"| {b['node']} | {_cell(b['owner'])} | {_cell(b['requirement'])} |"
        for b in report["acceptanceBlockers"]
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------- cli
def latest_live_evidence(directory: Path = EVIDENCE_DIR) -> Path | None:
    files = sorted(directory.glob("live-probes-*.json"))
    return files[-1] if files else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--registry", type=Path, default=registry_validator.DEFAULT_REGISTRY
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="run GET-only public probes and save the evidence",
    )
    parser.add_argument(
        "--live-evidence", type=Path, help="live probe JSON (default: latest committed)"
    )
    parser.add_argument("--static", action="store_true", help="ignore live evidence")
    parser.add_argument(
        "--write-pack",
        action="store_true",
        help="write the dated evidence pack (md + json)",
    )
    parser.add_argument(
        "--candidate-evidence",
        action="store_true",
        help="print registry evidence candidates",
    )
    args = parser.parse_args(argv)

    registry = registry_validator._load(args.registry)
    live = None
    if args.live:
        live = run_live_probes(registry)
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out = EVIDENCE_DIR / f"live-probes-{live['observedAt'][:10]}.json"
        out.write_text(
            json.dumps(live, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"Wrote {out.relative_to(ROOT)}", file=sys.stderr)
    elif not args.static:
        path = args.live_evidence or latest_live_evidence()
        if path:
            live = json.loads(path.read_text(encoding="utf-8"))

    report = build_report(registry, live)
    if report.get("registryValid") is False:
        args.candidate_evidence = args.write_pack = False
    if args.candidate_evidence:
        print(json.dumps(candidate_evidence(report), indent=2))
    elif args.write_pack:
        stamp = (report["liveEvidenceObservedAt"] or "static")[:10]
        json_out = EVIDENCE_DIR / f"evidence-pack-{stamp}.json"
        md_out = PACK_DIR / f"PRODUCTION-VALIDATION-{stamp}.md"
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        json_out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        md_out.write_text(render_markdown(report), encoding="utf-8", newline="\n")
        print(
            f"Wrote {json_out.relative_to(ROOT)} and {md_out.relative_to(ROOT)}",
            file=sys.stderr,
        )
    else:
        print(
            json.dumps(
                {
                    k: report[k]
                    for k in ("verdict", "summary", "checks", "hardFailures")
                },
                indent=2,
            )
        )
    for failure in report["hardFailures"]:
        print(f"HARD FAILURE: {failure}", file=sys.stderr)
    return 1 if report["hardFailures"] else 0


if __name__ == "__main__":
    sys.exit(main())

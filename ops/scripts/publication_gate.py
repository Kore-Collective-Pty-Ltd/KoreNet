#!/usr/bin/env python3
"""KoreNet publication gate executor.

Executes the owner-authored publication checklist manifest
(config/releases/kore-cards-kcm1-kcm2-crm-publication-checklist.v1.json)
and produces a signed-evidence receipt.

Doctrine:
  * FAIL CLOSED. Any required check that is not measured and has no supplied
    external evidence is a blocking failure. Evidence is never invented.
  * READ ONLY. This tool probes DNS/TCP/TLS/HTTP health. It performs no
    financial execution, no deployment mutation, no program activation.
  * Software publication and card-program financial activation are evaluated
    separately, per the manifest principle. Programs default to
    PROGRAM_DISABLED.

Evidence model (--evidence FILE, JSON):
  {
    "receipt": {"buildId": "...", "imageDigest": "...", "deploymentRunId": "...",
                "rollbackReference": "...", "releaseId": "..."},
    "checks":  {"ENTRA_IDENTITY_PASS": {"status": "PASS", "source": "...",
                                        "reference": "..."}, ...},
    "programs": {"GBC-AG-CARDS": {"checks": {...}, "vaultFunding": {...}}}
  }

Exit codes: 0 = software publication passes (GO_LIVE_ACTIVE or
GO_LIVE_PLATFORM_ONLY_PROGRAMS_DISABLED), 2 = NO_GO, 3 = configuration error.
"""

import argparse
import datetime
import json
import os
import socket
import ssl
import subprocess
import sys
import uuid
import urllib.request
import urllib.error

TIMEOUT_SECONDS = 10
HEALTH_PATHS = ("/health", "/healthz", "/status/health")

PASS = "PASS"
FAIL = "FAIL"
NOT_MEASURED = "NOT_MEASURED"


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def iso_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def result(status, detail="", source="", value=None):
    r = {"status": status, "detail": detail, "evidenceSource": source}
    if value is not None:
        r["value"] = value
    return r


# --------------------------------------------------------------------------
# Measured (live) checks — PUB-02 plus recorded artifact facts.
# --------------------------------------------------------------------------

def check_dns(host):
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        return result(FAIL, f"DNS resolution failed: {exc}")
    addrs = sorted({i[4][0] for i in infos})
    return result(PASS, f"resolved to {', '.join(addrs)}", "live:dns")


def check_tcp_443(host):
    try:
        with socket.create_connection((host, 443), timeout=TIMEOUT_SECONDS):
            return result(PASS, "TCP 443 connect succeeded", "live:tcp")
    except OSError as exc:
        return result(FAIL, f"TCP 443 connect failed: {exc}")


def check_tls(host):
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=TIMEOUT_SECONDS) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as tls:
                cert = tls.getpeercert()
                not_after = cert.get("notAfter", "")
                expiry = datetime.datetime.strptime(
                    not_after, "%b %d %H:%M:%S %Y %Z"
                ).replace(tzinfo=datetime.timezone.utc)
                days = (expiry - datetime.datetime.now(datetime.timezone.utc)).days
                if days < 0:
                    return result(FAIL, f"certificate expired {not_after}")
                return result(
                    PASS,
                    f"TLS {tls.version()} handshake ok, cert valid {days}d "
                    f"(expires {not_after})",
                    "live:tls",
                )
    except (ssl.SSLError, OSError) as exc:
        return result(FAIL, f"TLS handshake failed: {exc}")


def check_http_health(host):
    ctx = ssl.create_default_context()
    attempts = []
    for path in HEALTH_PATHS:
        url = f"https://{host}{path}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "korenet-publication-gate/1.0"})
            with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS, context=ctx) as resp:
                body = resp.read(2048).decode("utf-8", "replace")
                if 200 <= resp.status < 400:
                    return result(PASS, f"GET {path} -> {resp.status}: {body[:160]}", "live:http")
                attempts.append(f"{path}={resp.status}")
        except urllib.error.HTTPError as exc:
            attempts.append(f"{path}={exc.code}")
            if 200 <= exc.code < 400:
                return result(PASS, f"GET {path} -> {exc.code}", "live:http")
        except (urllib.error.URLError, OSError) as exc:
            attempts.append(f"{path}=err({exc.reason if hasattr(exc, 'reason') else exc})")
    return result(FAIL, f"no healthy endpoint ({'; '.join(attempts)})")


def check_hostname_routing(targets, dns_results):
    """Passes when every host resolves to at least one address.

    If the four surfaces share ingress IPs, routing is hostname-based; that is
    acceptable only when each host's own HTTP health check already passed
    (verified separately), which proves the shared ingress routes correctly.
    """
    ip_sets = {}
    for name, host in targets.items():
        try:
            infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
            ip_sets[name] = {i[4][0] for i in infos}
        except socket.gaierror:
            ip_sets[name] = set()
    unresolved = [n for n, ips in ip_sets.items() if not ips]
    if unresolved:
        return result(FAIL, f"unresolved hosts: {', '.join(unresolved)}")
    all_ips = set().union(*ip_sets.values())
    shared = len(all_ips) < sum(len(v) for v in ip_sets.values())
    unhealthy = [n for n, r in dns_results.items() if r["http"]["status"] != PASS]
    if unhealthy:
        return result(
            FAIL,
            f"shared-IP routing cannot be proven; unhealthy hosts: {', '.join(unhealthy)}",
        )
    note = "shared ingress IPs detected; hostname routing proven by per-host health" if shared else "distinct IPs"
    return result(PASS, f"{note} ({sorted(all_ips)})", "live:dns")


def check_source_commit(repo_root):
    commit = os.environ.get("KORE_SOURCE_COMMIT")
    if not commit:
        try:
            commit = subprocess.check_output(
                ["git", "-C", repo_root, "rev-parse", "HEAD"],
                stderr=subprocess.DEVNULL, text=True, timeout=15,
            ).strip()
        except (OSError, subprocess.SubprocessError):
            commit = ""
    if commit:
        return result(PASS, f"source commit {commit}", "live:git", value=commit)
    return result(NOT_MEASURED, "no commit from env or git")


# --------------------------------------------------------------------------
# Evidence loading — checks that are not live-measurable require external
# evidence records. Missing evidence stays NOT_MEASURED (never invented).
# --------------------------------------------------------------------------

def load_evidence(path):
    if not path:
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def evidence_result(evidence_checks, check_id):
    rec = evidence_checks.get(check_id)
    if not rec:
        return result(NOT_MEASURED, "no external evidence supplied")
    status = str(rec.get("status", "")).upper()
    if status not in (PASS, FAIL):
        return result(NOT_MEASURED, f"evidence record present but status={status or 'empty'}")
    return result(status, rec.get("detail", ""), rec.get("source", "evidence-file"))


# --------------------------------------------------------------------------
# Gate evaluation
# --------------------------------------------------------------------------

LIVE_CHECK_IDS = {"HOSTNAME_ROUTING_CORRECT_WITH_SHARED_IP_IF_APPLICABLE",
                  "SOURCE_COMMIT_RECORDED"}
LIVE_SUFFIXES = ("DNS_PASS", "TCP_443_PASS", "TLS_PASS", "HTTP_APP_HEALTH_PASS")


def is_live_measured(manifest, check_id):
    if check_id in LIVE_CHECK_IDS:
        return True
    for t in manifest.get("targets", []):
        name = t["name"].upper()
        prefixes = [name, name[:-1]] if name.endswith("S") else [name]
        for prefix in prefixes:
            if check_id.startswith(f"{prefix}_") and check_id[len(prefix) + 1:] in LIVE_SUFFIXES:
                return True
    return False


def emit_template(manifest):
    """Evidence skeleton: every non-live check + receipt fields + programs."""
    skeleton = {
        "_instructions": (
            "Fill each record: status PASS or FAIL, source (where the evidence "
            "lives), detail, reference. Do NOT edit a record to PASS without "
            "the corresponding external evidence existing. Leave records out "
            "entirely for checks with no evidence -- absence is fail-closed."),
        "receipt": {
            "releaseId": manifest.get("publicationId", ""),
            "buildId": "",
            "imageDigest": "",
            "deploymentRunId": "",
            "rollbackReference": "",
            "correlationId": "",
        },
        "checks": {},
        "programs": {},
    }
    for section in manifest.get("releaseChecklists", []):
        for cid in section.get("checks", []):
            if not is_live_measured(manifest, cid):
                skeleton["checks"][cid] = {"status": "", "source": "", "detail": ""}
    activation = manifest.get("cardProgramActivationChecklist", {}).get("requiredChecks", [])
    vault = manifest.get("vaultAndFundingChecklist", {}).get("requiredChecks", [])
    program_names = {e["program"] for e in manifest.get("knownProgramExceptions", [])}
    for program in sorted(program_names):
        skeleton["programs"][program] = {
            "checks": {cid: {"status": "", "source": "", "detail": ""} for cid in activation},
            "vaultFunding": {cid: {"status": "", "source": "", "detail": ""} for cid in vault},
        }
    return skeleton


def evaluate_release(manifest, evidence, repo_root):
    evidence_checks = evidence.get("checks", {})
    targets = {t["name"].upper(): t["host"] for t in manifest.get("targets", [])}

    measured = {}
    for name, host in targets.items():
        measured[name] = {
            "dns": check_dns(host),
            "tcp": check_tcp_443(host),
            "tls": check_tls(host),
            "http": check_http_health(host),
        }
    measured["HOSTNAME_ROUTING"] = check_hostname_routing(targets, measured)
    measured["SOURCE_COMMIT"] = check_source_commit(repo_root)

    # Check IDs may use a singular prefix (CARD_DNS_PASS for target "CARDS").
    prefix_to_target = {}
    for name in targets:
        prefix_to_target[name] = name
        if name.endswith("S"):
            prefix_to_target[name[:-1]] = name

    def resolve(check_id):
        for prefix, name in prefix_to_target.items():
            if check_id.startswith(f"{prefix}_"):
                suffix = check_id[len(prefix) + 1:]
                key = {
                    "DNS_PASS": "dns",
                    "TCP_443_PASS": "tcp",
                    "TLS_PASS": "tls",
                    "HTTP_APP_HEALTH_PASS": "http",
                }.get(suffix)
                if key:
                    return measured[name][key]
        if check_id == "HOSTNAME_ROUTING_CORRECT_WITH_SHARED_IP_IF_APPLICABLE":
            return measured["HOSTNAME_ROUTING"]
        if check_id == "SOURCE_COMMIT_RECORDED":
            return measured["SOURCE_COMMIT"]
        return evidence_result(evidence_checks, check_id)

    checklists = []
    for section in manifest.get("releaseChecklists", []):
        checks = {cid: resolve(cid) for cid in section.get("checks", [])}
        verdict = PASS if all(c["status"] == PASS for c in checks.values()) else FAIL
        checklists.append({
            "id": section["id"],
            "name": section.get("name", ""),
            "required": section.get("required", True),
            "verdict": verdict,
            "checks": checks,
        })

    publication_pass = all(c["verdict"] == PASS for c in checklists if c["required"])
    return checklists, publication_pass, measured


def evaluate_programs(manifest, evidence, publication_pass):
    """Per-program activation. Default state is always PROGRAM_DISABLED."""
    activation = manifest.get("cardProgramActivationChecklist", {})
    required = activation.get("requiredChecks", [])
    vault_checks = manifest.get("vaultAndFundingChecklist", {}).get("requiredChecks", [])
    evidence_programs = evidence.get("programs", {})

    programs = set(evidence_programs)
    pinned = {}
    for exc in manifest.get("knownProgramExceptions", []):
        pinned[exc["program"]] = exc
        programs.add(exc["program"])

    outcomes = {}
    for program in sorted(programs):
        pev = evidence_programs.get(program, {})
        checks = {cid: evidence_result(pev.get("checks", {}), cid) for cid in required}
        vf = {cid: evidence_result(pev.get("vaultFunding", {}), cid) for cid in vault_checks}
        all_pass = (
            publication_pass
            and all(c["status"] == PASS for c in checks.values())
            and all(c["status"] == PASS for c in vf.values())
        )
        state = "PROGRAM_ACTIVE" if all_pass else activation.get(
            "defaultUnverifiedProgramState", "PROGRAM_DISABLED")
        entry = {
            "state": state,
            "activationChecks": checks,
            "vaultAndFundingChecks": vf,
        }
        if program in pinned and not all_pass:
            entry["pinnedReason"] = pinned[program].get("reason", "")
            entry["state"] = pinned[program].get("state", state)
        outcomes[program] = entry
    return outcomes


def build_receipt(manifest, evidence, actor, outcomes):
    gate = manifest.get("finalPublicationGate", {})
    overrides = evidence.get("receipt", {})

    fields = {}
    for field in gate.get("requiredReceiptFields", []):
        fields[field] = overrides.get(field) or "MISSING"

    fields["releaseId"] = overrides.get("releaseId") or manifest.get(
        "publicationId", "MISSING")
    if fields["sourceCommit"] == "MISSING":
        fields["sourceCommit"] = os.environ.get("KORE_SOURCE_COMMIT", "MISSING")
    fields["receiptId"] = f"RCP-{uuid.uuid4()}"
    fields["auditId"] = f"AUD-{uuid.uuid4()}"
    fields["correlationId"] = overrides.get("correlationId") or f"COR-{uuid.uuid4()}"
    fields["timestamp"] = iso_now()
    fields["actor"] = actor
    fields["verificationOutcome"] = outcomes["finalState"]

    missing = [k for k, v in fields.items() if v == "MISSING"]
    return fields, missing


def evaluate(manifest_path, evidence_path, actor, repo_root):
    with open(manifest_path, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)
    evidence = load_evidence(evidence_path)

    checklists, publication_pass, measured = evaluate_release(manifest, evidence, repo_root)
    source_commit_result = measured.get("SOURCE_COMMIT", {})
    if source_commit_result.get("status") == PASS and source_commit_result.get("value"):
        evidence.setdefault("receipt", {}).setdefault(
            "sourceCommit", source_commit_result["value"])
    programs = evaluate_programs(manifest, evidence, publication_pass)

    states = manifest.get("finalPublicationGate", {}).get("finalStates", [])
    if not publication_pass:
        final_state = "NO_GO"
    elif programs and all(p["state"] == "PROGRAM_ACTIVE" for p in programs.values()):
        final_state = "GO_LIVE_ACTIVE"
    else:
        final_state = "GO_LIVE_PLATFORM_ONLY_PROGRAMS_DISABLED"
    if states and final_state not in states:
        final_state = "NO_GO"

    outcomes = {
        "publicationId": manifest.get("publicationId"),
        "environment": manifest.get("environment"),
        "timestampUtc": iso_now(),
        "correlationId": f"COR-{uuid.uuid4()}",
        "softwarePublication": "PASS" if publication_pass else "FAIL",
        "checklists": checklists,
        "programs": programs,
        "finalState": final_state,
    }
    receipt, missing_fields = build_receipt(manifest, evidence, actor, outcomes)
    receipt["correlationId"] = outcomes["correlationId"] = receipt["correlationId"]
    outcomes["receipt"] = receipt
    outcomes["missingReceiptFields"] = missing_fields
    return outcomes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", required=True, help="Path to checklist JSON")
    parser.add_argument("--evidence", default=None,
                        help="JSON file of external evidence records for non-measurable checks")
    parser.add_argument("--actor", default=os.environ.get("KORE_ACTOR") or os.environ.get("USERNAME") or "unknown",
                        help="Operator identity recorded on the receipt")
    parser.add_argument("--repo-root", default=os.getcwd())
    parser.add_argument("--out", default=None, help="Receipt output directory")
    parser.add_argument("--emit-template", metavar="FILE",
                        help="Write an evidence skeleton for the manifest to FILE and exit")
    args = parser.parse_args(argv)

    if args.emit_template:
        with open(args.manifest, "r", encoding="utf-8") as fh:
            manifest = json.load(fh)
        with open(args.emit_template, "w", encoding="utf-8") as fh:
            json.dump(emit_template(manifest), fh, indent=2)
            fh.write("\n")
        print(f"evidence template written: {args.emit_template}", file=sys.stderr)
        return 0

    try:
        outcomes = evaluate(args.manifest, args.evidence, args.actor, args.repo_root)
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        print(json.dumps({"finalState": "NO_GO", "error": str(exc)}))
        return 3

    report = json.dumps(outcomes, indent=2)
    print(report)

    out_dir = args.out or os.path.join(os.getcwd(), "publication_gate_out")
    os.makedirs(out_dir, exist_ok=True)
    receipt_path = os.path.join(
        out_dir, f"publication_gate_receipt_{utcnow()}.json")
    with open(receipt_path, "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    print(f"receipt written: {receipt_path}", file=sys.stderr)

    return 0 if outcomes["finalState"] != "NO_GO" else 2


if __name__ == "__main__":
    sys.exit(main())

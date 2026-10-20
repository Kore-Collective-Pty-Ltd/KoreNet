#!/usr/bin/env python3
"""
KoreNet estate module discovery — Volume III seed.

Enumerates the real module/component estate of this repository and emits a
machine-readable discovery manifest (YAML) shaped on the KoreNation Volume II
companion-registry schema (section 05).

Scope: repository evidence only. Truth statuses are conservative:
  - DEPLOYMENT EVIDENCED   : deployable packaging present (Dockerfile+k8s/Chart)
  - IMPLEMENTATION EVIDENCED: code/config/agent-manifest observed in repo
  - DISCOVERED SOURCE      : named artifact/collection observed, content not
                             asserted beyond its existence
External connectivity and production truth are NEVER inferred here.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT_DEFAULT = REPO / "config" / "registry" / "estate-discovery.vol3.yaml"

SKIP_DIRS = {
    ".git", "bin", "obj", "node_modules", "__pycache__", ".vs", ".idea",
    "_publish", "__blobstorage__", ".pytest_cache", ".venv", "venv", "dist",
    "build", ".angular", ".next", "coverage", "TestResults", "packages",
}
CODE_MARKERS = (
    "*.csproj", "*.fsproj", "*.sln", "pyproject.toml", "requirements.txt",
    "package.json", "Cargo.toml", "go.mod",
)
DEPLOY_MARKERS = ("Dockerfile", "k8s.yaml", "Chart.yaml", "*.dockerfile")

DOMAIN_RULES = [
    (r"vault|custody|lockx", "Vault"),
    (r"gateway", "Gateway"),
    (r"settle|atomicsettlement|clearing", "Settlement"),
    (r"pay|swift|iso20022|rtgs|rail|remit|mt910|mt103|mt199|mt940|pacs\.|camt\.|gpi|uetr|kip|_pop|pop_|proof.?of.?payment|payshap|sepa|ach_|fedwire|wire_", "Payments"),
    (r"chain|bitcoin|solana|tron|ethereum|evm|validator|crypto|token|nft|dex|bridge|ovex|okx|binance|kraken|luno|valr|xapo|usdt|erc20|trc20|vale|omniversal", "Blockchain"),
    (r"sentinel|monitor|observ|pulse|guard|watchdog|prometheus|grafana|hummingbird|trace_|tracer", "Observability"),
    (r"lick|secur|aegis|praetor|quantum|token.?vault", "Security"),
    (r"treasury|nostro|vostro|liquid|ledger|recon|accounting|fx\.|money|ncd|yield|coupon|deposit", "Treasury / Ledger"),
    (r"koreid|identity|passport|auth|entra|credential|onboard", "Identity"),
    (r"audit|compliance|kyc|regulat|jurist|lex|governance|inspect|sanction|aml", "Governance / Compliance"),
    (r"agent|copilot|benjii|foundry|ai\.|mlg|essl|oracle|persona|train_", "Agents / AI"),
    (r"deploy|helm|chart|k8s|aks|infra|pipeline|orchestr|rollback", "Deployment / Platform"),
    (r"messag|event|signalr|teams|servicebus|rabbit|mail|notif|chat|broadcast", "Messaging / Comms"),
    (r"bank|fnb|absa|capitec|investec|jpm|citi|hsbc|barclays|wells|deutsche|emirates|gbcc|gba\b|csob|stanbic|ibutho|bofa|caisse|nedbank|tyme|bidvest|morgan|adcb|attijari|bmo|rbc|scotia|lloyds|metrobank|clearbank|openpayd|wise|revolut|sarb|ecb|\bwf_|chase|schwab|uob|dbs|hamilton|dtc", "Bank / Counterparty"),
    (r"portal|dashboard|omniview|webapp|ui\b|frontend|admin|console", "UX / Portal"),
    (r"card", "Cards"),
    (r"escrow", "Escrow"),
    (r"corridor", "Corridor"),
    (r"academy|education|training", "Academy"),
    (r"runbook|ops\b|doctor|diagnos|omega", "Operations"),
    (r"data|fabric|sql|postgres|redis|cosmos|migrat|backfill|seed", "Data"),
    (r"krpt|trigger", "KRPT / Automation"),
    (r"genesis", "Ledger / Genesis"),
    (r"sovereign|ksscp|korenation", "Governance"),
    (r"config", "Configuration"),
]

# Verb-prefix fallback for ops-scripts whose names carry no domain keyword.
SCRIPT_VERB_DOMAINS = [
    (r"^(execute|run|force|transmit|send|process|dispatch|submit|initiate|perform|invoke)_", "Ops Execution"),
    (r"^(generate|create|build|issue|register|produce|render|print|make)_", "Artifact Generation"),
    (r"^(verify|check|validate|test|audit|confirm|assert|inspect|probe)_", "Verification / QA"),
    (r"^(fix|repair|patch|update|resync|undo|restore|rebuild|correct|align|normalize)_", "Remediation / Maintenance"),
    (r"^(fetch|get|retrieve|pull|query|find|read|list|dump|export|download)_", "Data Retrieval"),
    (r"^(deploy|trigger|install|setup|activate|enable|disable|bootstrap|provision)_", "Deployment / Platform"),
    (r"^(sync|publish|push|upload|import|ingest|load|post)_", "Data Ops"),
    (r"^(watch|monitor|track|poll|scan)_", "Observability"),
    (r"^(approve|authorize|sign|attest|certify|gate)_", "Governance / Compliance"),
    (r"^(cancel|recall|reverse|reject|block|freeze|revoke|disable)_", "Risk Controls"),
    (r"^(train|score|simulate|eval)_", "Agents / AI"),
]

FILE_KIND = {
    ".py": "ops-script", ".ps1": "ops-script", ".sh": "ops-script",
    ".cs": "source", ".ts": "source", ".js": "source",
    ".yaml": "config", ".yml": "config", ".json": "config",
    ".md": "documentation", ".pdf": "documentation",
}


@dataclass
class Rec:
    module_id: str
    name: str
    kind: str
    location: str
    truth: str
    domain: str = "Unclassified"
    aliases: list = field(default_factory=list)
    interfaces: list = field(default_factory=list)
    notes: str = ""


def guess_domain(name: str, kind: str = "") -> str:
    low = name.lower()
    for pat, dom in DOMAIN_RULES:
        if re.search(pat, low):
            return dom
    if kind == "ops-script":
        for pat, dom in SCRIPT_VERB_DOMAINS:
            if re.search(pat, low):
                return dom
        return "Operations"
    if kind == "artifact-bundle":
        return "Evidence / Artifacts"
    return "Unclassified"


def has_marker(d: Path, patterns) -> bool:
    for p in patterns:
        if any(d.glob(p)):
            return True
    return False


def classify_dir(d: Path) -> tuple[str, str, str]:
    """Return (kind, truth, notes)."""
    is_test = bool(re.search(r"(tests?$|\.tests$|testclient|smoke|harness|benchmark)", d.name, re.I))
    code = has_marker(d, CODE_MARKERS) or any(d.glob("*.cs")) or any(d.glob("*.py")) or any(d.glob("*.ts"))
    chart = (d / "Chart.yaml").exists()
    docker = any(d.glob("Dockerfile*"))
    k8s = any(d.glob("k8s*.yaml")) or any(d.glob("k8s*.yml"))
    if chart:
        return ("helm-chart", "DEPLOYMENT EVIDENCED", "Helm packaging present")
    if code and (docker or k8s):
        kind = "test-project" if is_test else "service-module"
        return (kind, "DEPLOYMENT EVIDENCED", "code + container/k8s manifest")
    if code:
        kind = "test-project" if is_test else "code-module"
        return (kind, "IMPLEMENTATION EVIDENCED", "buildable/code markers present")
    if docker or k8s:
        return ("deployment-manifest", "DEPLOYMENT EVIDENCED", "manifests without detected code")
    return ("artifact-bundle", "DISCOVERED SOURCE", "no code/deploy markers detected")


def rel(p: Path) -> str:
    return str(p.relative_to(REPO)).replace("\\", "/")


def discover() -> list[Rec]:
    recs: list[Rec] = []
    n = 0

    def nid(prefix: str) -> str:
        nonlocal n
        n += 1
        return f"KORE-MOD-{n:05d}"

    root = REPO

    # --- structured collections -------------------------------------------
    def scan_collection(base: Path, prefix: str, kind_hint=None):
        if not base.is_dir():
            return
        for child in sorted(base.iterdir()):
            if child.name in SKIP_DIRS or not child.is_dir():
                continue
            kind, truth, notes = classify_dir(child)
            if kind_hint:
                kind = kind_hint
            recs.append(Rec(nid(prefix), child.name, kind, rel(child), truth,
                            guess_domain(child.name, kind), notes=notes))

    scan_collection(root / "services", "svc")
    scan_collection(root / "charts", "chart", kind_hint="helm-chart")
    scan_collection(root / "src", "src")

    # src nested projects (e.g. src/KoreNet.Ksscp/*)
    src = root / "src"
    if src.is_dir():
        for child in sorted(src.rglob("*.csproj")):
            if any(p in SKIP_DIRS for p in child.parts):
                continue
            d = child.parent
            if not any(r.location == rel(d) for r in recs):
                kind = "test-project" if re.search(r"tests?", d.name, re.I) else "code-module"
                recs.append(Rec(nid("src"), d.name, kind, rel(d),
                                "IMPLEMENTATION EVIDENCED", guess_domain(d.name, kind),
                                notes=f"project {child.name}"))

    # agent manifests
    agents_dir = root / ".github" / "agents"
    if agents_dir.is_dir():
        for f in sorted(agents_dir.glob("*.agent.md")):
            recs.append(Rec(nid("agt"), f.stem.replace(".agent", ""), "agent-manifest",
                            rel(f), "IMPLEMENTATION EVIDENCED", "Agents / AI",
                            notes="fleet agent manifest"))

    # OMEGAFINAL library sections
    oml = root / "OMEGAFINAL-LIBRARY"
    if oml.is_dir():
        for child in sorted(oml.iterdir()):
            if child.is_dir():
                recs.append(Rec(nid("oml"), child.name, "omegafinal-section",
                                rel(child), "IMPLEMENTATION EVIDENCED", "Operations",
                                notes="OMEGAFINAL-LIBRARY section"))

    # config domain dirs (one level)
    cfg = root / "config"
    if cfg.is_dir():
        for child in sorted(cfg.iterdir()):
            if child.is_dir() and child.name != "registry":
                recs.append(Rec(nid("cfg"), f"config/{child.name}", "config-domain",
                                rel(child), "IMPLEMENTATION EVIDENCED",
                                guess_domain(child.name, "config-domain")))

    # --- root-level directories --------------------------------------------
    structured = {"services", "charts", "src", "config", ".github", "agents",
                  "OMEGAFINAL-LIBRARY"}
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name in SKIP_DIRS or child.name in structured:
            continue
        if child.name.startswith("."):
            continue
        kind, truth, notes = classify_dir(child)
        recs.append(Rec(nid("root"), child.name, kind, rel(child), truth,
                        guess_domain(child.name, kind), notes=notes))

    # --- root-level operational scripts -------------------------------------
    for child in sorted(root.iterdir()):
        if child.is_file():
            ext = child.suffix.lower()
            kind = FILE_KIND.get(ext)
            if kind == "ops-script":
                recs.append(Rec(nid("ops"), child.name, kind, rel(child),
                                "IMPLEMENTATION EVIDENCED", guess_domain(child.name, kind),
                                notes="root operational script"))

    return recs


def emit_yaml(recs: list[Rec], out: Path):
    from collections import Counter
    kinds = Counter(r.kind for r in recs)
    truths = Counter(r.truth for r in recs)
    domains = Counter(r.domain for r in recs)

    with out.open("w", encoding="utf-8") as f:
        f.write("# KoreNet Estate Discovery Manifest — Volume III seed\n")
        f.write("# Generated by tools/module-discovery/discover_estate.py\n")
        f.write("# Truth statuses are repository-evidence only; external truth is not inferred.\n")
        f.write("generatedUtc: " + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
        f.write(f"totalRecords: {len(recs)}\n")
        f.write("summary:\n  byKind:\n")
        for k, c in kinds.most_common():
            f.write(f"    {json_key(k)}: {c}\n")
        f.write("  byTruthStatus:\n")
        for k, c in truths.most_common():
            f.write(f"    {json_key(k)}: {c}\n")
        f.write("  byDomain:\n")
        for k, c in domains.most_common():
            f.write(f"    {json_key(k)}: {c}\n")
        f.write("records:\n")
        for r in recs:
            f.write(f"  - moduleId: {r.module_id}\n")
            f.write(f"    canonicalName: {yq(r.name)}\n")
            f.write(f"    kind: {r.kind}\n")
            f.write(f"    domain: {yq(r.domain)}\n")
            f.write(f"    sourceLocation: {yq(r.location)}\n")
            f.write(f"    truthStatus: {yq(r.truth)}\n")
            if r.notes:
                f.write(f"    notes: {yq(r.notes)}\n")


def json_key(s: str) -> str:
    return s.replace(" ", "-").replace("/", "-").lower()


def yq(s: str) -> str:
    if re.search(r'[:#\[\]{}&*!|>\'"%@`]', s) or s != s.strip() or s == "":
        return '"' + s.replace('"', '\\"') + '"'
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    args = ap.parse_args()
    recs = discover()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    emit_yaml(recs, out)
    print(f"wrote {out} — {len(recs)} records")


if __name__ == "__main__":
    main()

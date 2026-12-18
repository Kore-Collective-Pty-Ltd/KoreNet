#!/usr/bin/env python3
"""OMEGA GAP MATRIX — component discovery.

Read-only scan of the KoreNet / KoreNation / L.I.F.E. repository.

Produces ``discovery.json`` consumed by ``generate.py``.

Every field emitted here is derived from a file that exists on disk. Nothing is
inferred about runtime behaviour: a component that ships a Dockerfile and a Helm
chart is recorded as having a Dockerfile and a Helm chart, never as "deployed".
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gap_catalog import FAMILY_OWNERSHIP  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "discovery.json"

# Directories that hold build output, evidence artifacts or vendored code rather
# than first-party components.
SKIP_DIR_NAMES = {
    ".git",
    ".vs",
    ".vscode",
    ".idea",
    "node_modules",
    "__pycache__",
    "bin",
    "obj",
    "dist",
    "build",
    "out",
    "venv",
    ".venv",
    "site-packages",
    ".pytest_cache",
    "__blobstorage__",
    ".artifacts",
    "artifacts",
    "evidence",
    "evidence_archive",
    "audit_packs",
    "deliverables",
    "Deliverables_Final",
    "Deliverables_Real",
    "documentation_output",
    "forensic_packages",
    "kip_reports",
    "payment_pdfs",
    "output_pdfs",
    "welcome-packs",
    "signed_transactions",
    "transfer_artifacts",
    "payment_artifacts",
    "runbook_artifacts",
    "_publish",
    "_rollback",
    "_manifests",
    "Quarantine",
    "archive",
    "kn-purge",
    ".tmp-nf",
    ".tmp_az_shim",
    ".az-utf8-shim",
}

SKIP_DIR_PATTERNS = [
    re.compile(r"^_?\d{2,}[a-z_]*_\d{6,}$"),  # 100m_usdt_..._20251226
    re.compile(r"_\d{8}_\d{6}$"),  # foo_20260102_140138
    re.compile(r"_\d{10}$"),  # foo_1764769745
    re.compile(r"^\.tmp"),
]

BUILD_MANIFESTS = {
    "csproj": "*.csproj",
    "package.json": "package.json",
    "pyproject.toml": "pyproject.toml",
    "requirements.txt": "requirements.txt",
    "go.mod": "go.mod",
    "Chart.yaml": "Chart.yaml",
    "pom.xml": "pom.xml",
    "build.gradle": "build.gradle",
}

SOURCE_EXT = {
    ".cs": "csharp",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".py": "python",
    ".go": "go",
    ".java": "java",
    ".kt": "kotlin",
    ".rs": "rust",
    ".sql": "sql",
    ".razor": "csharp",
    ".sol": "solidity",
    ".proto": "protobuf",
}

TEST_HINTS = re.compile(r"(^|[._-])(tests?|spec)([._-]|$)", re.IGNORECASE)


# --------------------------------------------------------------------------
# Family model (PART 2). Keyword -> family id. Ordered: first match wins for the
# primary family; every match is recorded in ``families``.
# --------------------------------------------------------------------------
FAMILIES: list[tuple[str, str, list[str]]] = [
    ("F01", "KORE NATION CORE", ["korenation", "kore-nation", "korenation.genesis"]),
    (
        "F02",
        "KORENET",
        [
            "korenet.api",
            "korenet.common",
            "korenet.platform",
            "korenet.shared",
            "korenet.connectivity",
            "korenet.topology",
            "korenet.config",
            "korenet.data",
        ],
    ),
    (
        "F03",
        "KORECHAIN",
        ["korechain", "chaindeployment", "blockchainmonitor", "korechain.validators"],
    ),
    ("F04", "KOREID", ["koreid", "koreid-portal", "koreidbanksettlement"]),
    ("F05", "KOREVAULT", ["korevault", "korevaultdao", "cardtokenvault", "vault"]),
    ("F06", "KOREROUTER", ["korerouter", "railsync", "messagingrail", "rails.module"]),
    ("F07", "KOREORACLE", ["koreoracle"]),
    ("F08", "KOREPULSE", ["korepulse"]),
    ("F09", "KOREVALUES", ["korevalues"]),
    (
        "F10",
        "KOREPAY",
        [
            "korepay",
            "korepayx",
            "payblockx",
            "paylocksx",
            "paylockx",
            "korepaymentmirror",
        ],
    ),
    (
        "F11",
        "KOREAUTH",
        ["korenet.auth", "quantumhandshake", "credentiallifecycle", "symbolic-login"],
    ),
    (
        "F12",
        "KOREGOVERNANCE",
        ["korenet.governance", "governancedashboard", "governance"],
    ),
    ("F13", "KORECOMPLIANCE", ["korecompliance", "compliance"]),
    ("F14", "KORESTANDARDS", ["koreiso20022", "koreiso", "iso20022"]),
    ("F15", "KOREPOLICY", ["policy", "toggle"]),
    ("F16", "KOREREPOSITORY", ["korerepository", "registries"]),
    ("F17", "KOREDEPOSITORY", ["koredepository", "depository"]),
    (
        "F18",
        "KOREORCHESTRATOR",
        [
            "koreorchestrator",
            "koreorch",
            "deploymentorchestrator",
            "enterprise.orchestration",
            "celestialquantumorchestrator",
            "lifeorchestrator",
            "life.orchestrator",
        ],
    ),
    (
        "F19",
        "KOREAI",
        ["koreai", "africanai", "azureaifoundry", "nvidiaaifoundry", "devinai"],
    ),
    ("F20", "SENTINEL", ["sentinel"]),
    ("F21", "KRPT", ["krpt"]),
    ("F22", "DQS", ["dqs"]),
    ("F23", "IFICH", ["ifich"]),
    ("F24", "AFRA", ["afra"]),
    ("F25", "ACB", ["acb.module", "acb"]),
    ("F26", "S.A.T.O.S.H.I.", ["satoshi", "emperorsatoshi"]),
    ("F27", "GRU", ["gru"]),
    ("F28", "KOREUP", ["koreup"]),
    ("F29", "GETBACK", ["getback"]),
    ("F30", "KORE TAXI", ["koretaxi", "kore-taxi"]),
    ("F31", "UBI", ["ubi"]),
    ("F32", "MEDICAL", ["healthcare", "medical"]),
    ("F33", "EDUCATION", ["education", "koreacademy"]),
    ("F34", "PASSPORT", ["korepassport", "passport"]),
    ("F35", "DIPLOMATIC", ["korediplomat", "diplomat"]),
    ("F36", "TREATY", ["treaty"]),
    ("F37", "DEBT", ["debt", "bond"]),
    ("F38", "TREASURY", ["koretreasury", "treasury"]),
    ("F39", "MONETARY LAYER", ["moneysupply", "m1token", "monetary"]),
    ("F40", "LEGACY-MONETARY TRANSITION", ["legacy-monetary", "monetary-transition"]),
    ("F41", "TOKENIZATION", ["tokenization", "tokenlaunch", "nft"]),
    ("F42", "MINTING", ["flashmint", "mint"]),
    ("F43", "BURN / RETIREMENT", ["burn", "retirement"]),
    (
        "F44",
        "LIQUIDITY",
        ["liquidity", "exchangeliquidity", "liquiditycard", "flashloan"],
    ),
    ("F45", "PRIVATE MARKETS", ["privatemarkets"]),
    ("F46", "PUBLIC MARKETS", ["publicmarkets", "koreexchange", "koredex"]),
    ("F47", "TRADING PAIRS", ["tradingpairs", "koretradex"]),
    ("F48", "SWAPPING", ["atomicswap", "swap"]),
    ("F49", "ARBITRAGE", ["arbitrage"]),
    ("F50", "ORACLES", ["oracle"]),
    (
        "F51",
        "CROSS-CHAIN BRIDGES",
        ["korebridge", "universalbridges", "bridgedeployment", "bridge"],
    ),
    ("F52", "BLOCK07", ["block07", "genesisblock07", "genesis"]),
    ("F53", "LEDGER HYDRATION", ["hydration"]),
    ("F54", "LEDGER MERGE", ["ledgermerge", "ledger-merge"]),
    (
        "F55",
        "LEDGER SYNCHRONIZATION",
        ["koreledger", "ledger.core", "ledgertruth", "ledger-truth", "ledger"],
    ),
    ("F56", "RAILSYNC", ["railsync"]),
    ("F57", "UETR", ["uetr"]),
    ("F58", "UV VERIFICATION", ["verify.service", "verification"]),
    (
        "F59",
        "BANK INTEGRATION",
        [
            "banking",
            "bankonboarding",
            "banks.module",
            "corebanking",
            "emiratesislamicbank",
            "jpm",
            "internationalreceptors",
            "bank",
        ],
    ),
    (
        "F60",
        "PAYMENT RAILS",
        [
            "rtgsconnector",
            "swiftgateway",
            "koreswiftnet",
            "fastpass",
            "onofframp",
            "payment",
        ],
    ),
    ("F61", "ISO 20022", ["iso20022", "koreiso20022"]),
    ("F62", "SWIFT CONNECTIVITY", ["swift", "koreswiftnet"]),
    ("F63", "CLEARING", ["settlementclearing", "clearing", "treasury_clearing"]),
    (
        "F64",
        "SETTLEMENT",
        [
            "koresettlement",
            "settlement",
            "atomicsettlement",
            "sovereignescrow",
            "escrow",
            "paymentfinality",
        ],
    ),
    ("F65", "RECONCILIATION", ["korereconcile", "reconcil", "paymentreconciliation"]),
    ("F66", "RESERVE MANAGEMENT", ["reserve", "nostromanagement"]),
    ("F67", "COLLATERAL", ["collateral"]),
    ("F68", "ASSET REGISTRY", ["assetregistry", "asset"]),
    ("F69", "SSI / VERIFIABLE CREDENTIALS", ["ssi", "verifiablecredential"]),
    (
        "F70",
        "SECURITY",
        ["security", "koreguard", "koreaegis", "korequantum", "invisible"],
    ),
    ("F71", "IDENTITY SECURITY", ["identity", "koreveritas", "korerecognition"]),
    (
        "F72",
        "KEY MANAGEMENT",
        ["keyvault", "lick", "licksovereign", "sovereignenvelope", "koresafe"],
    ),
    ("F73", "HSM", ["hsm", "signing-gateway"]),
    (
        "F74",
        "POST-QUANTUM SECURITY",
        ["quantum", "korequantum", "satellitemesh", "quantumsovereign", "qsm"],
    ),
    ("F75", "ZERO TRUST", ["zerotrust", "zero-trust", "mtls"]),
    (
        "F76",
        "OBSERVABILITY",
        [
            "monitoring",
            "observability",
            "omniview",
            "prometheus",
            "metrics",
            "koreperformance",
        ],
    ),
    ("F77", "SRE", ["watchdog", "koredoctor", "autoheal", "selfheal", "hachiko"]),
    ("F78", "DISASTER RECOVERY", ["disaster", "backup", "deadmanswitch", "recovery"]),
    ("F79", "AI GOVERNANCE", ["agent", "agents", "personatraining", "copilot"]),
    ("F80", "B.R.Y.A.N.", ["bryan.module", "bryan"]),
    ("F81", "L.A.U.R.A.", ["laura", "alie.module"]),
    ("F82", "L.I.F.E.", ["life.orchestrator", "life", "genesys"]),
    (
        "F83",
        "CIVILIZATION SERVICES",
        ["civilization", "koreone", "korenow", "korenext", "koremesh", "globalmesh"],
    ),
    (
        "F84",
        "GOVERNMENT / SOVEREIGN SERVICES",
        ["sovereign", "sovereignglobal", "gssc", "kcsa"],
    ),
    ("F85", "INTERNATIONAL RELATIONS", ["international", "usa.module", "sahara"]),
    ("F86", "BANKING PARTNERS", ["binance", "okx", "kraken", "partner"]),
    (
        "F87",
        "CENTRAL-BANK INTERFACES",
        ["centralbank", "sarb", "regulatorygateway", "gbcc"],
    ),
    ("F88", "INSTITUTIONAL PARTNERS", ["institutional", "kesf"]),
    (
        "F89",
        "DEVELOPER PLATFORM",
        ["sdk", "clients", "fleettoolsclient", "cli", "tools"],
    ),
    ("F90", "API / SDK", ["api", "swagger", "openapi", "protos"]),
    (
        "F91",
        "DATA PLATFORM",
        ["fabric", "microsoftfabric", "persistence", "vectormesh", "data"],
    ),
    (
        "F92",
        "EVENT PLATFORM",
        [
            "eventgrid",
            "eventbus",
            "servicebus",
            "signalr",
            "kafka",
            "controlplaneevents",
        ],
    ),
    (
        "F93",
        "WORKFLOW PLATFORM",
        ["workflow", "logicapps", "bpm", "runbook", "koreapprovals"],
    ),
    (
        "F94",
        "ADMINISTRATION",
        ["adminportal", "admin", "portal", "dashboard", "user-portal"],
    ),
    ("F95", "REPORTING", ["reporting", "report", "kip", "koreaudit"]),
    (
        "F96",
        "LEGAL / CONTRACT MANAGEMENT",
        ["legal", "contract", "smartcontract", "ucc", "jurist"],
    ),
    (
        "F97",
        "LICENSING / AUTHORITY REGISTRY",
        ["licens", "authority", "trusted-authorit"],
    ),
    ("F98", "RISK MANAGEMENT", ["risk", "quest", "inspectorgadget"]),
    (
        "F99",
        "AML / CFT / SANCTIONS",
        ["aml", "sanctions", "kyc", "screening", "sniffsniff"],
    ),
    (
        "F100",
        "PROGRAMME GOVERNANCE",
        ["programme", "pmo", "kors", "koreops", "gbcc.transactionflow"],
    ),
]

FAMILY_NAME = {fid: name for fid, name, _ in FAMILIES}


def should_skip(name: str) -> bool:
    if name in SKIP_DIR_NAMES:
        return True
    lowered = name.lower()
    return any(p.search(lowered) for p in SKIP_DIR_PATTERNS)


def classify_families(path_key: str) -> list[str]:
    hits: list[str] = []
    for fid, _name, keys in FAMILIES:
        if any(k in path_key for k in keys):
            hits.append(fid)
    return hits


def scan_component(root: Path) -> dict | None:
    """Collect file-level evidence for one candidate component directory."""
    manifests: Counter[str] = Counter()
    langs: Counter[str] = Counter()
    src_files = 0
    test_files = 0
    dockerfiles = 0
    chart = False
    k8s_yaml = 0
    readme = False
    total = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not should_skip(d)]
        rel_depth = len(Path(dirpath).relative_to(root).parts)
        if rel_depth > 6:
            dirnames[:] = []
            continue
        for fn in filenames:
            total += 1
            if total > 20000:
                break
            low = fn.lower()
            ext = os.path.splitext(fn)[1].lower()
            if low.startswith("dockerfile"):
                dockerfiles += 1
            elif fn == "Chart.yaml":
                chart = True
                manifests["Chart.yaml"] += 1
            elif ext == ".csproj":
                manifests["csproj"] += 1
            elif fn in (
                "package.json",
                "pyproject.toml",
                "requirements.txt",
                "go.mod",
                "pom.xml",
                "build.gradle",
            ):
                manifests[fn] += 1
            elif low in ("readme.md", "readme.rst", "readme.txt"):
                readme = True
            if ext in SOURCE_EXT:
                src_files += 1
                langs[SOURCE_EXT[ext]] += 1
                if TEST_HINTS.search(fn) or "test" in Path(dirpath).name.lower():
                    test_files += 1
            if ext in (".yaml", ".yml") and (
                "k8s" in dirpath.lower()
                or "kubernetes" in dirpath.lower()
                or "deploy" in dirpath.lower()
            ):
                k8s_yaml += 1

    if not manifests and dockerfiles == 0 and src_files < 3:
        return None

    return {
        "manifests": dict(manifests),
        "languages": dict(langs),
        "sourceFiles": src_files,
        "testFiles": test_files,
        "dockerfiles": dockerfiles,
        "helmChart": chart,
        "k8sManifests": k8s_yaml,
        "readme": readme,
    }


def tracked_dirs() -> set[str]:
    """Directories containing at least one tracked file, as posix-relative paths.

    Discovery is otherwise sensitive to whatever happens to be sitting in the
    working tree. This checkout is shared, so an in-flight component belonging to
    someone else would be counted as part of the repository and land in the
    published figures.
    """
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8", errors="replace")

    dirs: set[str] = set()
    for rel in out.split("\0"):
        if not rel:
            continue
        parts = PurePosixPath(rel).parts
        for i in range(1, len(parts)):
            dirs.add("/".join(parts[:i]))
    return dirs


def candidate_dirs() -> list[Path]:
    """Component roots: repo-root dirs plus the known component containers."""
    tracked = tracked_dirs()

    def is_tracked(path: Path) -> bool:
        return path.relative_to(REPO).as_posix() in tracked

    roots: list[Path] = []
    for entry in sorted(REPO.iterdir()):
        if (
            entry.is_dir()
            and not should_skip(entry.name)
            and not entry.name.startswith(".")
        ):
            if is_tracked(entry):
                roots.append(entry)
    for container in (
        "services",
        "Tools",
        "tools",
        "apps",
        "portals",
        "src",
        "modules",
        "charts",
        "clients",
        "cmd",
    ):
        base = REPO / container
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            if entry.is_dir() and not should_skip(entry.name) and is_tracked(entry):
                roots.append(entry)
    # de-duplicate while preserving order
    seen: set[Path] = set()
    unique: list[Path] = []
    for r in roots:
        if r not in seen:
            seen.add(r)
            unique.append(r)
    return unique


def load_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def build_reference_index() -> tuple[str, str, str]:
    """Concatenated CI, Helm and k8s text used for reference lookups."""

    def concat(paths: list[Path]) -> str:
        return "\n".join(load_text(p) for p in paths)

    wf = (
        list((REPO / ".github" / "workflows").glob("*.y*ml"))
        if (REPO / ".github" / "workflows").is_dir()
        else []
    )
    helm: list[Path] = []
    for base in (REPO / "helm", REPO / "Infrastructure" / "helm", REPO / "charts"):
        if base.is_dir():
            helm.extend(p for p in base.rglob("*.y*ml") if p.stat().st_size < 400_000)
    k8s: list[Path] = []
    for base in (
        REPO / "k8s",
        REPO / "Infrastructure" / "k8s",
        REPO / "deploy",
        REPO / "manifests",
    ):
        if base.is_dir():
            k8s.extend(p for p in base.rglob("*.y*ml") if p.stat().st_size < 400_000)
    return concat(wf).lower(), concat(helm).lower(), concat(k8s).lower()


def slug_variants(name: str) -> set[str]:
    base = name.lower()
    out = {base}
    out.add(base.replace(".module", "").replace(".service", "").replace(".host", ""))
    out.add(base.replace(".", "-"))
    out.add(base.replace(".", ""))
    out.add(re.sub(r"[^a-z0-9]+", "-", base).strip("-"))
    return {v for v in out if len(v) >= 4}


def main() -> int:
    ci_text, helm_text, k8s_text = build_reference_index()
    components: list[dict] = []
    name_index: defaultdict[str, list[str]] = defaultdict(list)

    for root in candidate_dirs():
        rel = root.relative_to(REPO).as_posix()
        ev = scan_component(root)
        if ev is None:
            continue

        variants = slug_variants(root.name)
        in_ci = any(v in ci_text for v in variants)
        in_helm = any(v in helm_text for v in variants)
        in_k8s = any(v in k8s_text for v in variants)

        path_key = rel.lower()
        fams = classify_families(path_key) or classify_families(root.name.lower())
        if not fams:
            fams = ["F02"]  # unclassified first-party code sits with the KORENET core

        primary_lang = (
            max(ev["languages"], key=ev["languages"].get) if ev["languages"] else "none"
        )
        is_test_project = bool(TEST_HINTS.search(root.name)) and ev["sourceFiles"] > 0

        has_tests = (
            ev["testFiles"] > 0
            or (REPO / f"{root.name}.Tests").is_dir()
            or (root / "tests").is_dir()
        )
        deployable = (
            ev["dockerfiles"] > 0
            or ev["helmChart"]
            or in_helm
            or in_k8s
            or ev["k8sManifests"] > 0
        )

        if is_test_project:
            status = "TEST_ONLY"
        elif ev["sourceFiles"] == 0:
            # A chart or manifest directory has no source because that is what it is. Scoring it
            # as unassessable code both understates family maturity and buries the directories
            # that genuinely cannot be assessed among packaging that never could be.
            packaging = (
                ev["helmChart"]
                or ev["k8sManifests"] > 0
                or ev["dockerfiles"] > 0
                or rel.startswith("charts/")
            )
            status = "PACKAGING" if packaging else "UNKNOWN"
        elif has_tests and deployable and in_ci:
            status = "COMPLETE"
        else:
            status = "PARTIAL"

        comp = {
            "componentId": "",  # assigned after sort
            "componentName": root.name,
            "path": rel,
            "families": fams,
            "primaryFamily": fams[0],
            "primaryFamilyName": FAMILY_NAME[fams[0]],
            "language": primary_lang,
            "languages": ev["languages"],
            "buildManifests": ev["manifests"],
            "sourceFiles": ev["sourceFiles"],
            "testFiles": ev["testFiles"],
            "hasTests": has_tests,
            "hasDockerfile": ev["dockerfiles"] > 0,
            "hasHelmChart": ev["helmChart"] or in_helm,
            "hasK8sManifest": ev["k8sManifests"] > 0 or in_k8s,
            "referencedInCi": in_ci,
            "hasReadme": ev["readme"],
            "deployable": deployable,
            "status": status,
            "statusBasis": "repository-evidence",
            "runtimeVerified": False,
            "confidence": "HIGH" if ev["sourceFiles"] > 20 else "MEDIUM",
        }
        components.append(comp)
        canonical = re.sub(r"[^a-z0-9]+", "", root.name.lower())
        # Only a component that carries source can compete for an identity. A
        # source-less directory holding just a Dockerfile or a chart is the
        # packaging for a module, named after it deliberately, not a rival
        # implementation of it. A directory whose only source files are tests
        # (e.g. charts/*/tests/test_*_smoke.py) is likewise packaging evidence,
        # not an implementation — it must not mint a competing identity.
        if ev["sourceFiles"] > ev["testFiles"]:
            name_index[canonical].append(rel)

    components.sort(key=lambda c: (c["primaryFamily"], c["componentName"].lower()))
    for i, c in enumerate(components, start=1):
        c["componentId"] = f"KC-{i:04d}"

    # Duplicate detection: same canonical name discovered at more than one path.
    dupes = {k: v for k, v in name_index.items() if len(v) > 1}
    dup_paths = {p for paths in dupes.values() for p in paths}
    for c in components:
        if c["path"] in dup_paths and c["status"] != "TEST_ONLY":
            c["duplicateOf"] = sorted(
                p
                for p in dupes[re.sub(r"[^a-z0-9]+", "", c["componentName"].lower())]
                if p != c["path"]
            )
            c["status"] = "DUPLICATE"

    family_rollup: dict[str, dict] = {}
    for fid, fname, _ in FAMILIES:
        members = [c for c in components if fid in c["families"]]
        rollup = {
            "familyId": fid,
            "familyName": fname,
            "componentCount": len(members),
            "componentsWithTests": sum(1 for c in members if c["hasTests"]),
            "componentsDeployable": sum(1 for c in members if c["deployable"]),
            "componentsInCi": sum(1 for c in members if c["referencedInCi"]),
            "componentsWithReadme": sum(1 for c in members if c["hasReadme"]),
            "sourceFiles": sum(c["sourceFiles"] for c in members),
            "statusCounts": dict(Counter(c["status"] for c in members)),
        }
        # Curated ownership decisions (G-P2-001): for families the path-keyword
        # rule cannot see, gap_catalog.FAMILY_OWNERSHIP records whether the capability
        # has a de-facto owner or intentionally stays embedded. This is a
        # decision record only — it does not change componentCount.
        decision = FAMILY_OWNERSHIP.get(fid)
        if decision:
            rollup["ownershipDecision"] = {
                "decision": decision["decision"],
                "implementingComponents": decision["implementingComponents"],
                "rationale": decision["rationale"],
                "evidence": decision["evidence"],
                "gap": decision["gap"],
            }
        family_rollup[fid] = rollup

    payload = {
        "repository": REPO.name,
        "repositoryPath": str(REPO),
        "scanScope": "first-party component directories (repo root + services/Tools/apps/portals/src/modules/charts/clients/cmd)",
        "componentCount": len(components),
        "duplicateNameGroups": len(dupes),
        "families": family_rollup,
        "components": components,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"components={len(components)} duplicateGroups={len(dupes)} -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

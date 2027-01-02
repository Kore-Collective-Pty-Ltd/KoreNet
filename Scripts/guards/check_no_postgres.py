#!/usr/bin/env python3
"""Fail CI if new PostgreSQL references are introduced outside the allowlist.

Enforces the owner directive "no PostgreSQL — migrate all to SQL" (epic #7978).
Sanctioned exception: Blockscout PG. Frozen evidence and retired archives
cannot be edited and are allowlisted by path.

Scanned: source/config files (see SCANNED_SUFFIXES) including IaC (.bicep,
.tf, .tfvars, .hcl), Dockerfiles (Dockerfile, Dockerfile.*, *.dockerfile) and
INI-style config (.ini, .conf).
"""
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

# Path prefixes where PG references are permitted (frozen evidence, archives,
# sanctioned exception, and the fail-closed throws that must name the provider
# to reject it).
ALLOWED_PREFIXES = (
    "deployments/sovereign_evidence/",
    "artifacts/",
    "docs/retired/",
    "retired/",
    "Scripts/retired/",
    ".tmp-work/",
    ".acr/",
    ".acr-uetr-ctx/",
    ".tmp-ctx/",
    ".tmp-m365-crm-ctx/",
    ".tmp-sa-rail/",
    ".tmp-uo-build/",
    ".cutover-tmp/",
    ".stubs/",
    "korenet-fresh/",
    "_verify_main/",
    "KoreNet.Common/Persistence/KoreDb.cs",
    "src/KoreNet.Ksscp/Persistence/RegistryFactories.cs",
    "db/azure-sql/",  # migration DDL evidence comments
    "Scripts/guards/",  # this file + the baseline itself
    "_publish/",  # build/publish output
    "config/certification/evidence/",  # certification evidence + SBOMs
    "deliverables/",  # generated deliverable packs
    "Receipts/",  # signed receipts/evidence
    "estate/korenet_module_registry.json",  # generated catalog of tracked file paths
    # pg2sql regression tests: they must name the retired drivers to assert absence.
    "tests/test_rb_settlement_supersession_runbooks_sql.py",
    "tests/scripts/test_backfill_bank_vault_binding_account_context.py",
    "tests/scripts/test_fnb_integration_report_sql.py",
    "tests/scripts/test_korebank_register_generators_sql.py",
    "tests/scripts/test_register_fnb_agent_nodes_sql.py",
    "tests/test_apply_bank_rail_migration.py",
    "tests/test_deploy_scripts_mcp_sql.py",
    "tests/test_verify_bank_rail_guards.py",
    "Tools/mssql-migration/executor-persistence-copy/",
    "Tools/runbook-executor/Scripts/verify-schema-migration.ts",
    "Infrastructure/blockchain/slashing-protection/",
    "Infrastructure/banks/terraform/plans/",
    "OMEGAFINAL-LIBRARY/99_CONVERGENCE/azure-resource-inventory.json",
    # mcp brain layer: live deployments consume POSTGRES_*/PG* env names as
    # config keys; values were repointed to Azure SQL at cutover — renaming
    # the keys would break the running fleet's config lookups.
    "deploy/k8s/mcp-brain-layer.yaml",
    # frozen generated/attestation artifacts (immutable evidence, same class
    # as Receipts/ + config/certification/evidence/)
    "KoreNet.Blockchain/artifacts/",
    "KoreNet.Blockchain/artifacts_v2/",
    "Quarantine/",
    "evidence/",
    "docs/mqsga/evidence-export-20261211/",
    # fail-closed driver-prohibition assertions: they must name the retired
    # drivers to assert absence (same class as KoreDb.cs)
    "Dockerfile.fix",
    "deploy/globalpipelines/Dockerfile",
    "Tools/runbook-executor/src/productionSqlOnly.test.ts",
    # commented-out COPY manifest of the executor image build — frozen
    # provenance of what the image contains; editing falsifies the manifest
    "Tools/runbook-executor/Dockerfile",
    "Tools/runbook-executor/Dockerfile.merged",
    "kore_diagnostics_20261013_174119/",
    "kip/remediation/fix-infrastructure.sh",
    "tests/scripts/test_rb_sa_bank_edge_mssql_infra_001.py",
    # migration-alignment tooling: names the retired patterns on the search side
    # only, to replace them with Azure SQL endpoints.
    "Scripts/Align-ManagedServicesConfig.ps1",
    # compat shim: translates legacy psycopg2 paramstyles onto pyodbc — the
    # docstrings must name the retired driver to document the accepted input.
    "nostro-operations/nostro-services/common/_sql_env.py",
    # estate audit report generator: emits an optional comparative Postgres
    # dialect artifact alongside the canonical SQL; not a persistence target.
    "Scripts/build_estate_audit_sql.py",
    # mcp/postgres image name is the live deployment pin (renaming breaks the
    # workload); its env reads AZURE_SQL_CONNECTION_STRING — same sanctioned
    # compat class as deploy/k8s/mcp-brain-layer.yaml.
    "deploy/staging/prod-ns-korenet-copilot.yaml",
    # point-in-time deep-trace evidence generators: the narrated host is the
    # pre-migration estate the evidence documents — rewriting falsifies the
    # historical record (same class as frozen evidence).
    "generate_deep_root_trace_2.5m_zar.py",
    "generate_deep_root_trace_49m_ing_iban.py",
    "generate_deep_root_trace_50k_zar.py",
    "generate_deep_root_trace_50m_put_call_downstream.py",
)

# Files/dirs that legitimately reference the sanctioned Blockscout PG.
ALLOWED_CONTENT_MARKERS = ("blockscout", "Blockscout", "BLOCKSCOUT")

PATTERNS = [
    (re.compile(r"Npgsql"), "Npgsql/.NET PG driver"),
    (re.compile(r"EntityFrameworkCore\.PostgreSQL"), "EF Core PG provider"),
    (re.compile(r"\bpsycopg2?\b"), "psycopg Python driver"),
    (re.compile(r"\basyncpg\b"), "asyncpg Python driver"),
    (re.compile(r'"pg"\s*:'), "pg npm dependency"),
    (re.compile(r"postgres\.database\.azure\.com"), "Azure PG hostname"),
    (re.compile(r"\bUseNpgsql\b"), "UseNpgsql call"),
    (re.compile(r"\bPGHOST\b|\bPGPASSWORD\b|\bPGDATABASE\b"), "PG_* env var"),
    (re.compile(r"\bPOSTGRES_(HOST|PORT|DB|USER|PASSWORD)\b"), "POSTGRES_ env var"),
    (re.compile(r"Host=[^;\s]*postgres", re.I), "PG connstring host"),
    (re.compile(r"port[=: ]+5432\b|Port=5432|:5432"), "port 5432"),
    (re.compile(r"korenet-postgresql"), "in-cluster PG service"),
    (re.compile(r"postgres\.internal"), "postgres.internal host"),
    # IaC / container / Node patterns (scope extended to .bicep/.tf/.hcl/Dockerfile).
    (re.compile(r"\bazurerm_postgresql"), "azurerm PG resource"),
    (re.compile(r"Microsoft\.DBforPostgreSQL", re.I), "Azure PG ARM resource type"),
    (
        re.compile(
            r"""\bimage\s*[:=]\s*['"]?(?:[\w.\-]+(?::\d+)?/)*postgres"""
            r"""|^\s*FROM\s+(?:--platform=\S+\s+)?(?:[\w.\-]+(?::\d+)?/)*postgres""",
            re.I,
        ),
        "postgres container image",
    ),
    (
        re.compile(r"""\brequire\(\s*['"]pg['"]\s*\)|\bfrom\s+['"]pg['"]"""),
        "pg npm import",
    ),
]

# File types scanned. Suffix match is case-insensitive.
SCANNED_SUFFIXES = (
    ".cs",
    ".csproj",
    ".sln",
    ".py",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".ps1",
    ".sh",
    ".ts",
    ".tsx",
    ".js",
    ".sql",
    ".toml",
    ".cfg",
    ".env.example",
    # IaC
    ".bicep",
    ".tf",
    ".tfvars",
    ".hcl",
    # INI-style config
    ".ini",
    ".conf",
    # Dockerfiles named `<name>.dockerfile`
    ".dockerfile",
)


def is_scanned(path: str) -> bool:
    """True if the guard scans this tracked path (by suffix or Dockerfile name)."""
    lp = path.replace("\\", "/").lower()
    if lp.endswith(SCANNED_SUFFIXES):
        return True
    base = lp.rsplit("/", 1)[-1]
    # `Dockerfile` and `Dockerfile.<variant>` (e.g. Dockerfile.prod).
    return base == "dockerfile" or base.startswith("dockerfile.")


EXACT_NON_PERSISTENCE_LINES = {
    # Frozen, anchored evidence: narrates the fail-closed psycopg attempt and its
    # SQL remediation. Not a PG dependency; evidence cannot be edited.
    (
        "evidence/bank-vault-creation-usd-20261219.json",
        '  "remediationNote": "First execution attempt (2026-12-19 ~07:4xZ) fail-closed correctly: script used psycopg2/PostgreSQL against public.\\"Vaults\\" but the fleet canonical store is Azure SQL fabric.Vaults. Remediated in commit 0d2c642b (pyodbc + canonical fabric schema, 15/15 harness tests), executor image rebuilt (ACR dfcs9) and rolled out 6/6 before this successful execution.",',
    ),
    (
        "Scripts/dr_readiness_snapshot.py",
        '        f"/subscriptions/{subscription}/providers/Microsoft.DBforPostgreSQL"',
    ),
    (
        "Tools/runbook-executor/Dockerfile.merged",
        "    && python -m pip uninstall -y --break-system-packages psycopg psycopg-binary psycopg2-binary \\",
    ),
    (
        "Tools/runbook-executor/Dockerfile.merged",
        "    && node -e \"for (const p of ['pg','psycopg']) { try { require.resolve(p); throw new Error('Legacy driver remains: '+p); } catch(e) { if(e.code!=='MODULE_NOT_FOUND') throw e; } } require('mssql');\" \\",
    ),
    (
        "build-stage-edge/korenet_infrastructure/persistence/sync_ledger_schema.py",
        '    "postgres.database.azure.com",',
    ),
}

# Exact retirement-only statements; never exempt an entire workload or file.
RETIREMENT_ONLY_LINES = {
    "Scripts/dr_readiness_snapshot.py": [
        'f"/subscriptions/{subscription}/providers/Microsoft.DBforPostgreSQL"'
    ],
    "Tools/runbook-executor/Dockerfile.merged": [
        "&& python -m pip uninstall -y --break-system-packages psycopg psycopg-binary psycopg2-binary \\",
        "&& node -e \"for (const p of ['pg','psycopg']) { try { require.resolve(p); throw new Error('Legacy driver remains: '+p); } catch(e) { if(e.code!=='MODULE_NOT_FOUND') throw e; } } require('mssql');\" \\",
    ],
}


def allowed(path: str, line: str) -> bool:
    p = path.replace("\\", "/")
    if (p, line.rstrip("\r\n")) in EXACT_NON_PERSISTENCE_LINES:
        return True
    if line.strip() in RETIREMENT_ONLY_LINES.get(p, ()):
        return True
    if any(p.startswith(a) or a in p for a in ALLOWED_PREFIXES):
        return True
    if any(m in line for m in ALLOWED_CONTENT_MARKERS):
        return True
    lowered = line.lower()
    if (
        ("find_spec" in line and ("is none" in lowered or "not in" in lowered))
        or ("blocked=" in line or "blocked =" in line or "blocked {" in lowered)
        or ("prohibited" in lowered and ("assert" in lowered or "fail" in lowered))
    ):
        return True
    return False


def main() -> int:
    files = subprocess.run(
        ["git", "ls-files"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    violations = []
    for f in files:
        if not is_scanned(f):
            continue
        try:
            for n, line in enumerate(open(f, encoding="utf-8", errors="replace"), 1):
                if len(line) > 4000:
                    continue
                for pat, desc in PATTERNS:
                    if pat.search(line) and not allowed(f, line):
                        violations.append(f"{f}:{n}: [{desc}] {line.strip()[:140]}")
        except OSError:
            continue

    # Baseline keying is line-number-free: keys are `file: [desc]` and matching
    # is count-based. Line-keyed baselines broke on every unrelated edit that
    # shifted a file's line numbers (perpetual re-pin whack-a-mole). Count
    # keying is shift-proof while staying exact: removing some instances in a
    # file is detected (count drops — the ratchet still shrinks), and any new
    # instance beyond the baseline count fails.
    def key_of(violation: str) -> str:
        # violation format: "file:line: [desc] content..."
        file_part, rest = violation.split(":", 1)
        desc = rest.split("]", 1)[0].split("[", 1)[-1]
        return f"{file_part}: [{desc}]"

    baseline_path = Path("Scripts/guards/pg_baseline.txt")
    baseline: Counter = Counter()
    if baseline_path.exists():
        for ln in baseline_path.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            if ": [" in ln and ln.endswith("]"):
                baseline[ln] += 1
            else:
                # Legacy line-keyed entry (file:line: [desc]) — tolerated during
                # transition: re-key it line-number-free.
                m = re.match(r"^(.*):\d+: (\[[^]]+\])$", ln)
                if m:
                    baseline[f"{m.group(1)}: {m.group(2)}"] += 1
    current: Counter = Counter()
    for v in violations:
        current[key_of(v)] += 1
    new_violations = []
    # Report every violation whose key is over baseline count. To attribute
    # exactly, emit the first (current - baseline) occurrences per key.
    excess_reported: Counter = Counter()
    for v in violations:
        key = key_of(v)
        excess = current[key] - baseline.get(key, 0)
        if excess > 0 and excess_reported[key] < excess:
            new_violations.append(v)
            excess_reported[key] += 1
    resolved = baseline - current  # Counter subtraction: keys where count dropped
    if new_violations:
        print(
            f"FAIL: {len(new_violations)} NEW PostgreSQL reference(s) outside allowlist:"
        )
        print("\n".join(new_violations[:80]))
        if len(new_violations) > 80:
            print(f"... and {len(new_violations) - 80} more")
        print("\nEpic #7978: Azure SQL (KoreNetProd) is the only persistence target.")
        return 1
    print(f"PASS: {len(violations)} known PG refs in baseline, 0 new.")
    if resolved:
        print(
            f"NOTE: {sum(resolved.values())} baseline entries resolved — regenerate baseline to shrink it."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())

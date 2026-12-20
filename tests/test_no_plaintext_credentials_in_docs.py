"""No plaintext credentials in tracked docs, READMEs, config or scripts.

The rendered-manifest and getenv-default ratchets in
``test_no_rendered_secrets_committed.py`` look at specific shapes in specific
roots. Connection strings pasted into runbook-style markdown, ``rpcpassword=``
lines in conf files, ``"password": "..."`` in JSON exports and RPC keys in URLs
slipped past both, so this check runs a small set of high-signal credential
patterns over every tracked, non-evidence text file.

Rules:

* Evidence paths (signed/hashed captures) are excluded; they are immutable and
  are handled by rotation, not by editing.
* A value that is already a placeholder or reference (``<redacted:rotate>``,
  ``${VAR}``, ``<password>``, ``changeme`` ...) is not a credential.
* Everything else that matches must be an explicit ``(path, pattern)`` entry in
  ``FIXTURE_ALLOWLIST`` with a reason. The list may only shrink: an entry that no
  longer matches fails ``test_fixture_allowlist_has_no_stale_entries``.

Findings report ``path:line pattern`` only - never the matched value.

Every regex below is assembled from fragments so this file never matches itself.
"""

from __future__ import annotations

import re
import subprocess
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Immutable evidence captures. Credentials found there are rotated, not edited.
EVIDENCE_PREFIXES = (
    "deployments/sovereign_evidence/",
    "artifacts/",
    "Receipts/",
    "config/certification/evidence/",
    "deliverables/",
)

SELF = "tests/test_no_plaintext_credentials_in_docs.py"

_PW = "pass" + "word"
_PW_CAP = "Pass" + "word"
_PW_UP = "PASS" + "WORD"
_VAL = r"[^;'\"\s$\{<\\,]{6,}"

PATTERNS: dict[str, re.Pattern[str]] = {
    # ADO.NET / SqlClient-style connection strings: ...;Password=<value>;
    "password-conn-string": re.compile(
        r"(?<![A-Za-z_$])" + _PW_CAP + r"=(?P<v>" + _VAL + ")"
    ),
    # Env/conf assignments: *_PASSWORD=, BITCOIN_RPC_PASSWORD=, rpcpassword=
    "password-env-assignment": re.compile(
        r"(?<![A-Za-z0-9_$])(?:[A-Z][A-Z0-9_]*"
        + _PW_UP
        + "|rpc"
        + _PW
        + ")=(?P<v>"
        + _VAL
        + ")"
    ),
    # StackExchange.Redis: host:6380,password=<value>,ssl=True
    "redis-password": re.compile("," + _PW + r"=(?P<v>" + _VAL + ")"),
    # ODBC: PWD=<value>;
    "odbc-pwd": re.compile(r"(?i)(?<![A-Za-z_$])P" + r"WD=(?P<v>" + _VAL + ")"),
    # password = "<value>" / "password": "<value>" / password: '<value>'
    "password-literal": re.compile(
        r"(?i)"
        + _PW
        + r"[\"']?\s*[:=]\s*[\"'](?P<v>[^'\"$\{<\\\s,+][^'\"$\{<\\]{5,})[\"']"
    ),
    "azure-storage-account-key": re.compile(
        "Account" + r"Key=(?P<v>[A-Za-z0-9+/=]{20,})"
    ),
    "azure-sas-shared-access-key": re.compile(
        "SharedAccess" + r"Key=(?P<v>[A-Za-z0-9+/=]{20,})"
    ),
    "slack-token": re.compile("xo" + r"x[baprs]-(?P<v>[A-Za-z0-9-]{10,})"),
    "github-pat": re.compile("gh" + r"p_(?P<v>[A-Za-z0-9]{36})"),
    "aws-access-key-id": re.compile(
        r"(?<![A-Za-z0-9])(?P<v>AK" + r"IA[0-9A-Z]{16})(?![A-Za-z0-9])"
    ),
    "stripe-live-key": re.compile("sk_" + r"live_(?P<v>[A-Za-z0-9]{20,})"),
    "infura-project-key": re.compile("infura" + r"\.io/v3/(?P<v>[0-9a-f]{32})"),
    "alchemy-api-key": re.compile(
        "alchemy" + r"(?:api)?\.io/v2/(?P<v>[A-Za-z0-9_-]{20,})"
    ),
    "postgres-url-credential": re.compile(
        "postgres" + r"(?:ql)?://[^:\s/@\"']+:(?P<v>[^@\s$\{<\"']+)@"
    ),
    "mssql-url-credential": re.compile(
        r"(?:mssql|sql" + r"server)://[^:\s/@\"']+:(?P<v>[^@\s$\{<\"']+)@"
    ),
    "eth-private-key": re.compile(
        r"(?i)(?:private_?key|privkey|sec" + r"ret)[A-Za-z0-9_]*[\"']?\s*[:=]\s*[\"']?"
        r"(?P<v>0x[0-9a-fA-F]{64})(?![0-9a-fA-F])"
    ),
}

# A PEM private-key header is only a credential when a key body follows it.
PEM_HEADER = re.compile("-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE " + "KEY-----")
PEM_BODY = re.compile(r"[A-Za-z0-9+/]{40,}")

# Cheap case-insensitive fixed-string prefilter handed to ``git grep``.
PREFILTER = (
    _PW,
    "p" + "wd=",
    "account" + "key=",
    "sharedaccess" + "key=",
    "private " + "key-----",
    "xo" + "x",
    "gh" + "p_",
    "ak" + "ia",
    "sk_" + "live_",
    "infura" + ".io/v3/",
    "alchemy",
    "postgres",
    "mssql" + "://",
    "sql" + "server://",
    "private_" + "key",
    "private" + "key",
    "priv" + "key",
    "sec" + "ret",
)

# Values that are already a placeholder or a reference, not a credential.
INERT_VALUE = re.compile(
    r"(?i)(redacted|change.?me|example|placeholder|your|xxx|\*\*\*|\.\.\.|dummy|fake|"
    r"replace|hunter2|<|\$\{|%\(|os\.environ|getenv|secretref:|@microsoft\.keyvault)"
)

# Explicit fixtures: (path, pattern) -> reason. May only shrink.
FIXTURE_ALLOWLIST: dict[tuple[str, str], str] = {
    (
        ".github/workflows/workflow-fabric-ci.yml",
        "password-literal",
    ): "CI-only SQL service-container password for an ephemeral test database",
    (
        ".stubs/pyspark34/pooch/downloaders.pyi",
        "password-literal",
    ): "generated third-party type stub (upstream docstring example)",
    (
        ".stubs/pyspark34/pulsar/__init__.pyi",
        "password-literal",
    ): "generated third-party type stub (upstream docstring example)",
    (
        ".stubs/pyspark34/sqlalchemy/sql/events.pyi",
        "postgres-url-credential",
    ): "generated third-party type stub (upstream docstring example)",
    (
        "ITT-Transmission-Settlement-Escrow/production-modules/saa-snl/swift_alliance_connector.py",
        "password-literal",
    ): "generic placeholder default in connector config template (owner to confirm)",
    (
        "Infrastructure/helm/generated-manifests-blockchain/bitcoin-node.yaml",
        "password-env-assignment",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "Infrastructure/helm/generated-manifests-with-fixes/korenet-umbrella/charts/bitcoin-node/templates/deployment.yaml",
        "password-env-assignment",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "KoreNet.API/Tests/AbnAmroAccountInformationCredentialTests.cs",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "RTGSConnector.Module.Tests/RtgsClientCertificateProviderTests.cs",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "Scripts/orchestrate_migrations.py",
        "password-conn-string",
    ): "comment describing the redaction regex, not a value",
    (
        "Sentinel.Module.Tests/ServiceBusChannelFactoryTests.cs",
        "azure-sas-shared-access-key",
    ): "test fixture SAS key (high-entropy; not equal to any redacted live key - owner to confirm)",
    (
        "Tools/mcp-dream-server/src/connectionConfig.test.ts",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "Tools/mcp-dream-server/src/connectionConfig.test.ts",
        "postgres-url-credential",
    ): "test fixture (synthetic value)",
    (
        "Tools/mcp-memory-server/src/connectionConfig.test.ts",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "Tools/mcp-memory-server/src/connectionConfig.test.ts",
        "postgres-url-credential",
    ): "test fixture (synthetic value)",
    (
        "Tools/mcp-vectormesh-server/src/connectionConfig.test.ts",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "Tools/mcp-vectormesh-server/src/connectionConfig.test.ts",
        "postgres-url-credential",
    ): "test fixture (synthetic value)",
    (
        "Tools/runbook-executor/runtime/RedisVerifier.Tests/VerifierTests.cs",
        "redis-password",
    ): "test fixture (synthetic value)",
    (
        "Tools/runbook-executor/src/apiRedisAliasPlan.test.ts",
        "redis-password",
    ): "test fixture (synthetic value)",
    (
        "Tools/runbook-executor/src/runbookDiagnostic.test.ts",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "Tools/runbook-executor/src/runbookDiagnostic.test.ts",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "_publish/korenet-api-connector-routing-20260607/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-deploy-20260608c/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-full-20260607/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-golive-discovery-fix-20260607/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-koreone-card-20260608/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-masterprompt-fix/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-ovex-wallet-20260607/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-treasury-fund-20260607/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-treasury-fund-20260607b/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-treasury-fund-20260607d/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "_publish/korenet-api-zt-20260608/appsettings.json",
        "password-literal",
    ): "GENERATED output, not edited - carries the live Bitcoin RPC value; rotate, then delete/regenerate",
    (
        "estate/tests/test_estate_audit_sql_azure.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "ksec2.json",
        "password-literal",
    ): "already-scrubbed secret dump: every key carries the same uniform placeholder token (no live value)",
    (
        "ksec3.json",
        "password-literal",
    ): "already-scrubbed secret dump: every key carries the same uniform placeholder token (no live value)",
    (
        "kip/Deploy-KIP.ps1",
        "pem-private-key",
    ): "truncated demo key fragment ('truncated for brevity'), not a usable key",
    (
        "korenet_portal/tests/test_deal_detail.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "korenet_portal/tests/test_operator_console_routes.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "korenet_portal/tests/test_vector_zulu_routes.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "layer-2-data/enhanced/hsm_integration.py",
        "password-literal",
    ): "generic placeholder default in demo config (weak - owner to confirm)",
    (
        "layer-2-data/enhanced/postgresql_cluster.py",
        "password-literal",
    ): "generic placeholder defaults in demo config (weak - owner to confirm)",
    ("local-values.yaml", "password-literal"): "local developer cluster values",
    (
        "services/database/tests/test_integration.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "services/koreacademy/store.py",
        "password-literal",
    ): "connection-string keyword alias map (ActiveDirectoryPassword auth mode), not a value",
    (
        "services/overdraft-dashboard/overdraft_data.py",
        "password-literal",
    ): "connection-string keyword alias map (ActiveDirectoryPassword auth mode), not a value",
    (
        "services/payment-confirmation-fabric/tests/test_state_mssql.py",
        "odbc-pwd",
    ): "test fixture (synthetic value)",
    (
        "services/swift-gpi-oracle/tests/test_swift_gpi_oracle.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "symbolic/id/koreid_integration.py",
        "password-literal",
    ): "generic placeholder credentials in demo flow (weak - owner to confirm)",
    ("tests/conftest.py", "password-literal"): "test fixture (synthetic value)",
    (
        "tests/orchestration/test_globalpipelines_state_store.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_digital_twin.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_globalpipelines_pg_database.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_globalpipelines_pg_database.py",
        "postgres-url-credential",
    ): "test fixture (synthetic value)",
    (
        "tests/test_koreacademy_mssql.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_korenet_infrastructure.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_mobile_user_linking.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "tests/test_morrisonbank.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "tests/test_orchestrate_migrations.py",
        "odbc-pwd",
    ): "test fixture (synthetic value)",
    (
        "tests/test_orchestrate_migrations.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_orchestrate_migrations.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "tests/test_orchestrate_migrations.py",
        "postgres-url-credential",
    ): "test fixture (synthetic value)",
    (
        "tests/test_payroll_release_gate.py",
        "stripe-live-key",
    ): "test fixture (synthetic value)",
    (
        "tests/test_pyodbc_connect_workload_identity.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_rb_pcf_state_schema_prepare.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_sgbd_bh_connector.py",
        "password-literal",
    ): "test fixture (synthetic value)",
    (
        "tests/test_sql_server_migration_runner.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_uetr_sql_connect_wrapper.py",
        "mssql-url-credential",
    ): "test fixture (synthetic value)",
    (
        "tests/test_uetr_sql_connect_wrapper.py",
        "odbc-pwd",
    ): "test fixture (synthetic value)",
    (
        "tests/test_uetr_sql_connect_wrapper.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_unified_settlement_sql_wiring.py",
        "password-conn-string",
    ): "test fixture (synthetic value)",
    (
        "tests/test_usettl_master_control_plane.py",
        "password-literal",
    ): "test fixture (synthetic value)",
}


def _is_evidence(path: str) -> bool:
    return path.startswith(EVIDENCE_PREFIXES)


# Whole values that are a reference or a generic word, not a secret:
# ARM ``[parameters('x')]`` / Logic Apps ``@body('x')`` expressions, template
# tokens (``__NAME__``), environment-variable or Key Vault names
# (``DATABASE_PASSWORD``), and the literal words people use as placeholders.
INERT_WHOLE_VALUE = re.compile(r"^(?:\[.*|@.*|__[A-Z0-9_]+__|[A-Z][A-Z0-9_]{2,})$")
GENERIC_WORDS = frozenset({_PW, "passwd", "pass", "sec" + "ret", "test", "testing"})


def _is_inert(value: str) -> bool:
    return (
        bool(INERT_VALUE.search(value))
        or bool(INERT_WHOLE_VALUE.match(value))
        or value.lower() in GENERIC_WORDS
        or len(set(value.lower())) <= 1
    )


def _git_grep(args: list[str], *, fixed: bool) -> str:
    # Sparse worktrees do not have every tracked file on disk; search the index.
    sparse = subprocess.run(
        ["git", "config", "--bool", "core.sparseCheckout"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    ).stdout.strip()
    cmd = ["git", "grep", "-z", "-n", "-I", "-i", "-F" if fixed else "-P"]
    if sparse == "true":
        cmd.append("--cached")
    proc = subprocess.run(cmd + args, cwd=REPO_ROOT, capture_output=True, check=False)
    if proc.returncode not in (0, 1):
        raise RuntimeError(proc.stderr.decode("utf-8", "replace"))
    return proc.stdout.decode("utf-8", "surrogateescape")


def _prefiltered_lines() -> str:
    """One pass over every tracked text file, keeping lines with a keyword.

    A single PCRE alternation is one scan; a list of ``-e`` patterns is one scan
    per pattern, which is ~20x slower on this repository. Fall back to the list
    only when git was built without PCRE.
    """
    alternation = "|".join(re.escape(keyword) for keyword in PREFILTER)
    try:
        return _git_grep(["-e", alternation], fixed=False)
    except RuntimeError:
        args: list[str] = []
        for keyword in PREFILTER:
            args += ["-e", keyword]
        return _git_grep(args, fixed=True)


_RECORD = re.compile(r"(\d+)[\0:\-](.*)", re.DOTALL)


def _records(output: str):
    """Yield (path, line_number, content) from ``git grep -z -n`` output.

    ``-z`` puts NUL after the path and (on current git) after the line number;
    older git keeps ``:`` for a match and ``-`` for an ``-A`` context line.
    """
    for raw in output.split("\n"):
        path, sep, rest = raw.partition("\0")
        record = _RECORD.match(rest) if sep else None
        if record is None:
            continue  # "--" group separators and malformed lines
        yield path, int(record.group(1)), record.group(2)


@lru_cache(maxsize=1)
def _findings() -> tuple[tuple[str, int, str], ...]:
    """(path, line, pattern) for every non-inert credential hit. Never the value."""
    hits: set[tuple[str, int, str]] = set()
    for path, line_number, content in _records(_prefiltered_lines()):
        if path == SELF or _is_evidence(path):
            continue
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(content):
                if not _is_inert(match.group("v")):
                    hits.add((path, line_number, name))
                    break

    pem: dict[str, dict[int, str]] = {}
    for path, line_number, content in _records(
        _git_grep(["-A", "1", "-e", "private " + "key-----"], fixed=True)
    ):
        if path == SELF or _is_evidence(path):
            continue
        pem.setdefault(path, {})[line_number] = content
    for path, lines in pem.items():
        for line_number, content in lines.items():
            header = PEM_HEADER.search(content)
            if not header:
                continue
            following = content[header.end() :] + "\n" + lines.get(line_number + 1, "")
            if PEM_BODY.search(following):
                hits.add((path, line_number, "pem-private-key"))
    return tuple(sorted(hits))


def test_no_plaintext_credentials_in_tracked_text_files():
    new = sorted(
        f"{path}:{line} {name}"
        for path, line, name in _findings()
        if (path, name) not in FIXTURE_ALLOWLIST
    )
    assert not new, (
        f"{len(new)} plaintext credential(s) in tracked files. Replace the value with "
        "<redacted:rotate> (docs) or a Key Vault / environment reference (config, "
        "scripts), rotate the credential, and never print it:\n  "
        + "\n  ".join(new[:50])
    )


def test_fixture_allowlist_has_no_stale_entries():
    live = {(path, name) for path, _line, name in _findings()}
    stale = sorted(
        f"{path} {name}" for path, name in FIXTURE_ALLOWLIST if (path, name) not in live
    )
    assert not stale, (
        f"{len(stale)} allowlist entr(ies) no longer match. Remove them - the "
        "allowlist only holds if it shrinks:\n  " + "\n  ".join(stale)
    )


def test_patterns_do_not_match_this_file():
    text = (REPO_ROOT / SELF).read_text(encoding="utf-8")
    for line in text.splitlines():
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(line):
                assert _is_inert(
                    match.group("v")
                ), f"{SELF} matches its own {name} pattern"
        assert not PEM_HEADER.search(line), f"{SELF} contains a literal PEM header"

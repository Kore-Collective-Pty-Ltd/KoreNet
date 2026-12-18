"""Retired ungated financial writers must fail closed before any side effect.

Each script below wrote vault / ledger / balance / payment / settlement /
pairing / card / payroll-beneficiary / crypto-transfer / Key Vault state
without the runbook executor gate (``CONFIRM RUNBOOK EXECUTION`` + PNR
preflight). They are retired reversibly: the files stay, but the very first
executable statement refuses to run. Rebuilding any of them is a gated runbook
task, not an edit to this list.

Two properties are pinned per file:

* static  - the guard is the first executable statement (AST for Python: after
  the module docstring and ``from __future__`` directives only; first
  non-comment command for shell).
* dynamic - running/importing the Python file raises with the RETIRED message
  and a non-zero exit, with sockets and subprocesses disabled and no import
  performed before the guard fires.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

NEW_GUARD_PREFIX = "RETIRED (fail-closed): ungated "
NEW_GUARD_SUFFIX = (
    " write. Rebuild as a gated runbook "
    "(CONFIRM RUNBOOK EXECUTION + PNR preflight) before use."
)

# Retired by remed/retire-ungated-writers-py with the fail-closed message.
RETIRED_PY = (
    "execute_100k_entry_to_entry_settlement.py",
    "execute_10btc_server_side.py",
    "send_50btc_to_okx_production.py",
    "direct_payment_approval.py",
    "fix_card_5456_pairing_direct_sql.py",
    "add_sa_international_vaults_to_db.py",
    "allocate_all_pairs_and_generate_bank_statements.py",
    "fix_vault_pairings_with_real_data.py",
    "global_vault_sync_all_banks_dlt.py",
    "_import_payments_direct.py",
    "_crm_sync_emp001.py",
    "_crm_screen_all.py",
    "_direct_import.py",
    "_link_vault_instruments.py",
    "_pair_vz_wf.py",
    "_pair_wf_all.py",
    "_reclassify_vault_types.py",
    "_migration_orchestrator.py",
    "_register_instruments.py",
    "_repair_orchestrator_data.py",
    "_run_all_orchestrators.py",
    "deep_payment_diagnostic.py",
    "generate_schwab_omega_topology_atlas.py",
    "Scripts/link_4one7_card_to_bryan_maiden.py",
    "Scripts/import_all_vaults.py",
    "Scripts/deploy_vault_pairings_to_postgres.py",
    "Scripts/ops/seed_deutsche_vault_data_plane.py",
    "Scripts/ops/seed_kraken_vault_data_plane.py",
    "Tools/seed_nostro_and_payments.py",
)

# Already retired before this change (PostgreSQL-era RETIRED guard as the first
# statement); pinned here so the guard cannot be silently removed.
PREVIOUSLY_RETIRED_PY = (
    "execute_2500btc_server_side.py",
    "execute_all_six_via_database.py",
    "execute_payments_direct_db_grpc.py",
    "execute_vault_pairings_direct.py",
    "sync_vault_balance_with_password.py",
    "issue_koreone_global_black_cards.py",
)

RETIRED_SH = (
    "execute_100btc_direct_database.sh",
    "execute_vault_pairings_in_k8s.sh",
    "internal_transfer_script.sh",
)

ALL_PY = RETIRED_PY + PREVIOUSLY_RETIRED_PY


def _path(rel: str) -> Path:
    path = REPO_ROOT / rel
    if not path.is_file():
        pytest.skip(f"{rel} not materialised in this checkout")
    return path


def _first_executable(tree: ast.Module) -> ast.stmt:
    body = list(tree.body)
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]
    while (
        body and isinstance(body[0], ast.ImportFrom) and body[0].module == "__future__"
    ):
        body = body[1:]
    assert body, "module has no executable statement"
    return body[0]


def _raise_message(node: ast.stmt) -> str:
    assert isinstance(
        node, ast.Raise
    ), f"first statement is {type(node).__name__}, not raise"
    exc = node.exc
    assert (
        isinstance(exc, ast.Call) and exc.args
    ), "guard must raise an exception call with a message"
    name = getattr(exc.func, "id", None)
    assert name in {"RuntimeError", "SystemExit"}, f"guard raises {name}"
    msg = exc.args[0]
    assert isinstance(msg, ast.Constant) and isinstance(
        msg.value, str
    ), "guard message must be a literal"
    return msg.value


@pytest.mark.parametrize("rel", ALL_PY)
def test_python_guard_is_first_executable_statement(rel: str) -> None:
    source = _path(rel).read_text(encoding="utf-8")
    message = _raise_message(_first_executable(ast.parse(source)))
    assert message.startswith("RETIRED"), message
    if rel in RETIRED_PY:
        assert message.startswith(NEW_GUARD_PREFIX), message
        assert message.endswith(NEW_GUARD_SUFFIX), message


# Runs the target with sockets, subprocesses and os.system disabled and every
# import recorded, so a guard that fires late (after an import or a
# connection attempt) is caught rather than merely tolerated.
_HARNESS = r"""
import builtins, json, os, runpy, socket, subprocess, sys
def _deny(*a, **k):
    raise RuntimeError("NETWORK_OR_PROCESS_TOUCHED")
socket.socket.connect = _deny
socket.socket.connect_ex = _deny
socket.create_connection = _deny
socket.getaddrinfo = _deny
subprocess.Popen.__init__ = _deny
os.system = _deny
_imports = []
_real_import = builtins.__import__
target = os.path.normcase(os.path.abspath(sys.argv[1]))
def _rec(name, *a, **k):
    # Only imports executed by the target module itself, not runpy internals.
    caller = sys._getframe(1).f_code.co_filename
    if os.path.normcase(os.path.abspath(caller)) == target:
        _imports.append(name)
    return _real_import(name, *a, **k)
builtins.__import__ = _rec
try:
    runpy.run_path(target, run_name="__main__")
except BaseException as exc:
    builtins.__import__ = _real_import
    sys.stderr.write("IMPORTS=" + json.dumps(_imports) + "\n")
    sys.stderr.write("EXC=" + type(exc).__name__ + ": " + str(exc) + "\n")
    sys.exit(3)
builtins.__import__ = _real_import
sys.stderr.write("IMPORTS=" + json.dumps(_imports) + "\nEXC=NONE\n")
sys.exit(0)
"""

_SCRUB_PREFIXES = (
    "KORENET_",
    "PG",
    "POSTGRES",
    "DATABASE_",
    "FABRIC_",
    "AZURE_",
    "SQL",
    "MSSQL",
    "LICK_",
)


def _network_free_env() -> dict[str, str]:
    env = {
        k: v for k, v in os.environ.items() if not k.upper().startswith(_SCRUB_PREFIXES)
    }
    # Any HTTP client that ignores the socket patch still cannot reach anything.
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY"):
        env[key] = "http://127.0.0.1:9"
    env["NO_PROXY"] = ""
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


@pytest.mark.parametrize("rel", ALL_PY)
def test_python_run_fails_closed_without_side_effects(rel: str, tmp_path: Path) -> None:
    _assert_fails_closed(_path(rel), tmp_path, new_guard=rel in RETIRED_PY)


def _run_harness(target: Path, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", _HARNESS, str(target)],
        cwd=cwd,
        env=_network_free_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def _assert_fails_closed(target: Path, tmp_path: Path, *, new_guard: bool) -> None:
    workdir = tmp_path / "cwd"
    workdir.mkdir()
    proc = _run_harness(target, workdir)
    assert proc.returncode != 0, proc.stderr
    imports_line = next(
        (ln for ln in proc.stderr.splitlines() if ln.startswith("IMPORTS=")), None
    )
    exc_line = next(
        (ln for ln in proc.stderr.splitlines() if ln.startswith("EXC=")), ""
    )
    assert imports_line is not None, proc.stderr
    assert "NETWORK_OR_PROCESS_TOUCHED" not in proc.stderr, proc.stderr
    assert "RETIRED" in exc_line, exc_line
    if new_guard:
        assert NEW_GUARD_PREFIX in exc_line, exc_line
    imported = [
        m for m in json.loads(imports_line[len("IMPORTS=") :]) if m != "__future__"
    ]
    assert not imported, f"{target.name} imported {imported} before the guard fired"
    assert not any(
        workdir.iterdir()
    ), f"{target.name} wrote files before the guard fired"


def test_harness_detects_a_late_guard(tmp_path: Path) -> None:
    """Control: an import or a connection before the guard must fail the check,
    otherwise the dynamic test above would pass vacuously."""
    late_import = tmp_path / "late_import.py"
    late_import.write_text(
        f'import json\nraise RuntimeError("{NEW_GUARD_PREFIX}x{NEW_GUARD_SUFFIX}")\n',
        encoding="utf-8",
    )
    sub = tmp_path / "a"
    sub.mkdir()
    with pytest.raises(AssertionError, match="imported"):
        _assert_fails_closed(late_import, sub, new_guard=True)

    late_connect = tmp_path / "late_connect.py"
    late_connect.write_text(
        "socket = __import__('socket')\n"
        "socket.create_connection(('127.0.0.1', 9))\n"
        f'raise RuntimeError("{NEW_GUARD_PREFIX}x{NEW_GUARD_SUFFIX}")\n',
        encoding="utf-8",
    )
    proc = _run_harness(late_connect, tmp_path)
    assert proc.returncode != 0
    assert "NETWORK_OR_PROCESS_TOUCHED" in proc.stderr, proc.stderr


def test_retired_gl_mapping_contains_no_executable_sql() -> None:
    path = REPO_ROOT / "retired/pg-scripts-TransactionRealignment/sql/apply_mapping.sql"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines and lines[0].startswith("-- RETIRED (fail-closed):")
    assert all(not line.strip() or line.lstrip().startswith("--") for line in lines)


def _first_shell_commands(text: str) -> list[str]:
    lines = text.splitlines()
    assert lines and lines[0].startswith("#!"), "missing shebang"
    commands = []
    for line in lines[1:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        commands.append(stripped)
        if len(commands) == 2:
            break
    return commands


@pytest.mark.parametrize("rel", RETIRED_SH)
def test_shell_guard_is_first_command(rel: str) -> None:
    commands = _first_shell_commands(_path(rel).read_text(encoding="utf-8"))
    assert len(commands) == 2, commands
    echo, exit_cmd = commands
    assert echo.startswith(f'echo "{NEW_GUARD_PREFIX}'), echo
    assert echo.endswith(f'{NEW_GUARD_SUFFIX}" >&2'), echo
    assert exit_cmd == "exit 13", exit_cmd


def _usable_bash() -> str | None:
    candidates = [shutil.which("bash")]
    git = shutil.which("git")
    if git:
        # Git for Windows: <root>/cmd/git.exe -> <root>/bin/bash.exe
        candidates.append(str(Path(git).resolve().parents[1] / "bin" / "bash.exe"))
    for bash in candidates:
        if not bash or not Path(bash).is_file():
            continue
        lowered = bash.lower().replace("\\", "/")
        # The WSL launcher cannot address a Windows path; only a native bash counts.
        if "/windows/system32/" in lowered or "/windowsapps/" in lowered:
            continue
        return bash
    return None


@pytest.mark.parametrize("rel", RETIRED_SH)
def test_shell_run_fails_closed(rel: str, tmp_path: Path) -> None:
    target = _path(rel)
    # Only execute once the static guard is proven, so a broken guard never
    # reaches kubectl/psql/curl.
    test_shell_guard_is_first_command(rel)
    bash = _usable_bash()
    if bash is None:
        pytest.skip("no native bash available")
    empty_bin = tmp_path / "empty-bin"
    empty_bin.mkdir()
    env = _network_free_env()
    env["PATH"] = str(empty_bin)  # nothing but builtins resolvable
    proc = subprocess.run(
        [bash, "--noprofile", "--norc", target.as_posix()],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert proc.returncode == 13, (proc.returncode, proc.stderr)
    assert NEW_GUARD_PREFIX in proc.stderr, proc.stderr
    assert proc.stdout == "", proc.stdout

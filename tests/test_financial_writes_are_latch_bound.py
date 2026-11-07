"""Every write to a financial table must be latch-bound.

A write path that does not consult the autonomy latch cannot be stopped. This
walks the Python tree, finds functions that write to a financial table, and
fails when one is not bound by ``require_autonomy``.

The estate starts with 46 unbound paths, so a test that simply demands zero
would be red on day one and switched off by the second week. Instead the known
set is pinned in ``financial_write_baseline.txt`` and the gate is a ratchet: a
new unbound write fails the build, and binding one requires removing its line,
so the baseline can only shrink. A stale entry also fails, otherwise the list
would quietly fill with paths that no longer exist and stop meaning anything.

Regenerate after binding a path::

    python -m tests.test_financial_writes_are_latch_bound --update-baseline
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import sys
import warnings
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = Path(__file__).with_name("financial_write_baseline.txt")

# Tables where a write asserts something about money, custody or settlement.
FINANCIAL_TABLES = {
    "vault_forced_credits",
    "settlement_transactions",
    "transactions",
    "transaction_legs",
    "escrowsettlements",
    "treasurytransfers",
    "vaultbalances",
    "vaults",
    "sovereign_vaults",
    "linked_bank_accounts",
    "bankaccountpairings",
    "nostro_accounts",
    "credit_lines",
    "cardtransactions",
    "card_transactions",
    "crm_payments",
    "instrument_registry",
    "ncd_issuances",
    "inward_confirmations",
    "stagedtransactions",
}

# A table identifier in any dialect the estate writes: bare, ANSI/T-SQL quoted
# ("x", [x]) or MySQL-style (`x`). The SQL Server port in #7910 moved most writes
# to bracketed names and MERGE statements, which a bare-word pattern cannot see.
_IDENT = (
    r"(?:\[[^\]\r\n]+\]|\"[^\"\r\n]+\"|'[^'\r\n]+'|`[^`\r\n]+`|[A-Za-z_][A-Za-z0-9_]*)"
)

_WRITE_RE = re.compile(
    r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO|MERGE)\s+"
    rf"(?:{_IDENT}\s*\.\s*)*({_IDENT})",
    re.IGNORECASE,
)


# T-SQL updates through an alias name the real table only in the FROM clause:
# ``UPDATE p SET ... FROM crm.crm_payments AS p``.
_ALIAS_UPDATE_RE = re.compile(
    r"\bUPDATE\s+([A-Za-z_][A-Za-z0-9_]*)\s+SET\b.*?\bFROM\s+"
    rf"(?:{_IDENT}\s*\.\s*)*({_IDENT})\s+(?:AS\s+)?\1\b",
    re.IGNORECASE | re.DOTALL,
)


def _written_tables_in(text: str) -> set[str]:
    tables = {_table_name(t) for _, t in _WRITE_RE.findall(text)}
    tables |= {_table_name(t) for _, t in _ALIAS_UPDATE_RE.findall(text)}
    return tables & FINANCIAL_TABLES


def _table_name(identifier: str) -> str:
    return identifier.strip("[]\"'`").lower()


# Directories that describe schema or exercise code rather than running against
# production state. A migration is the one legitimate way to touch these tables
# without a latch, because it runs before there is anything to protect.
EXCLUDED_PARTS = {
    ".git",
    ".venv",
    ".tmp",
    ".acr",
    "korenet-fresh",
    "build-stage-edge",
    "node_modules",
    "migrations",
    "migrations-sql",
    "Migrations",
    "tests",
    "test",
    "obj",
    "bin",
}

LATCH_CALLS = {"require_autonomy", "read_latch", "assert_may_act"}


def _is_excluded_dir(name: str) -> bool:
    return (
        name in EXCLUDED_PARTS
        or name.startswith(".tmp-")
        or name.startswith(".wt-")
        or name.startswith(".buildctx")
        or name.startswith("_")
    )


def _python_files(root: Path):
    """Walk the tree pruning excluded directories as we go.

    ``rglob`` would descend into .git, node_modules and every scratch copy first
    and only then let a filter reject them, which is most of the runtime.

    ``Scripts/x.py`` and ``Scripts/x.py`` are both tracked for 571 paths, and on a
    case-sensitive filesystem both materialise, so each finding is reported once
    per case. Twins are collapsed only when their content matches after newline
    normalisation: a divergent twin is different code and must still be reported,
    which is how the unhardened Scripts/morgan_stanley/ms_vale_proxy_server.py
    stayed visible while its hardened uppercase twin passed.
    """
    groups: dict[str, list[Path]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _is_excluded_dir(d)]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            path = Path(dirpath) / fn
            key = path.relative_to(root).as_posix().lower()
            groups.setdefault(key, []).append(path)

    for paths in groups.values():
        if len(paths) == 1:
            yield paths[0]
            continue
        # Only twinned paths pay for reading bytes.
        seen: set[str] = set()
        for path in sorted(paths, key=str):
            try:
                raw = path.read_bytes()
            except OSError:
                yield path
                continue
            digest = hashlib.sha256(
                raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            ).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            yield path


_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def _own_nodes(fn: ast.AST):
    """Nodes belonging to ``fn`` itself, not to functions nested inside it.

    Without this a write in a nested helper is attributed to every enclosing
    function too, so one write counts several times and binding the helper does
    not clear the parents.
    """
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        node = stack.pop()
        if isinstance(node, _FUNC):
            continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


# services/crm-portal keeps its SQL in a JSON catalog next to the module and
# calls it by plan ID, e.g. ``main_query("CRM_5428", ...)``. The SQL text never
# appears in the Python, so without following the ID those writes are invisible.
CATALOG_CALLS = {"main_query": "main_pool_catalog.json"}


def _plan_sql(plan: object) -> list[str]:
    """Every SQL string in a catalog plan, including its registered fragments."""
    if isinstance(plan, str):
        return [plan]
    if isinstance(plan, dict):
        return [s for v in plan.values() for s in _plan_sql(v)]
    if isinstance(plan, list):
        return [s for v in plan for s in _plan_sql(v)]
    return []


@lru_cache(maxsize=None)
def _load_catalog(path: Path) -> dict:
    try:
        catalog = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return catalog if isinstance(catalog, dict) else {}


def _catalog_sql(call: ast.Call, module_dir: Path | None) -> list[str]:
    name = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
    if module_dir is None or name not in CATALOG_CALLS or not call.args:
        return []
    plan_id = call.args[0]
    if not (isinstance(plan_id, ast.Constant) and isinstance(plan_id.value, str)):
        return []
    catalog = _load_catalog(module_dir / CATALOG_CALLS[name])
    return _plan_sql(catalog.get(plan_id.value))


def _string_constants(tree: ast.Module) -> dict[str, str]:
    """Module-level ``NAME = "..."`` assignments."""
    out: dict[str, str] = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out[target.id] = node.value.value
    return out


@lru_cache(maxsize=None)
def _sibling_constants(path: Path) -> dict[str, str]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            return _string_constants(ast.parse(path.read_text(encoding="utf-8")))
    except (SyntaxError, ValueError, OSError):
        return {}


def _module_sql(tree: ast.Module, module_dir: Path) -> dict[str, str]:
    """SQL held in module-level constants, including ones imported from a
    sibling module (``from sqlserver_store import INSERT_TRANSACTION``).
    Moving the statement out of the function must not hide the write."""
    names = _string_constants(tree)
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            sibling = module_dir / (node.module.replace(".", "/") + ".py")
            if not sibling.is_file():
                continue
            consts = _sibling_constants(sibling)
            for alias in node.names:
                if alias.name in consts:
                    names[alias.asname or alias.name] = consts[alias.name]
    return names


def _tables_written(
    fn: ast.AST,
    module_dir: Path | None = None,
    module_sql: dict[str, str] | None = None,
) -> set[str]:
    found: set[str] = set()
    for child in _own_nodes(fn):
        texts: list[str] = []
        if isinstance(child, ast.Constant) and isinstance(child.value, str):
            texts.append(child.value)
        elif isinstance(child, ast.Name) and module_sql and child.id in module_sql:
            texts.append(module_sql[child.id])
        elif isinstance(child, ast.Call):
            texts.extend(_catalog_sql(child, module_dir))
        for text in texts:
            found |= _written_tables_in(text)
    return found


def _calls_latch(fn: ast.AST) -> bool:
    for child in _own_nodes(fn):
        if isinstance(child, ast.Call):
            name = getattr(child.func, "id", None) or getattr(child.func, "attr", None)
            if name in LATCH_CALLS:
                return True
    return False


_FROM_IMPORT_RE = re.compile(r"^from\s+([A-Za-z_][\w.]*)\s+import\b", re.MULTILINE)


def _imports_sibling_sql(source: str, module_dir: Path) -> bool:
    for module in _FROM_IMPORT_RE.findall(source):
        sibling = module_dir / (module.replace(".", "/") + ".py")
        if sibling.is_file() and any(
            _written_tables_in(text) for text in _sibling_constants(sibling).values()
        ):
            return True
    return False


@lru_cache(maxsize=1)
def find_unbound_writes(root: Path = REPO_ROOT) -> tuple[str, ...]:
    """Return ``path::function#n`` for every financial write not latch-bound.

    Names repeat heavily — one file here defines ``_q`` 96 times — so the key
    carries an ordinal. Keyed on name alone, binding one ``_q`` would clear the
    baseline entry for all of them. The ordinal is used rather than a line number
    so that editing anything above a write does not fake a new violation.

    Cached: the scan walks the whole tree, and four tests asking independently
    would walk it four times.
    """
    unbound: list[str] = []
    for py in _python_files(root):
        rel = py.relative_to(root)
        try:
            source = py.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        # Parsing every file dominates the runtime and nearly none of them
        # mention a financial table. Cheap reject first.
        lowered = source.lower()
        if (
            not any(t in lowered for t in FINANCIAL_TABLES)
            and not any(f"{call}(" in source for call in CATALOG_CALLS)
            and not _imports_sibling_sql(source, py.parent)
        ):
            continue

        try:
            # Scanned files contain bad escapes of their own; their warnings are
            # not this gate's output.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(source)
        except (SyntaxError, ValueError, OSError):
            continue

        seen: dict[str, int] = {}
        module_sql = _module_sql(tree, py.parent)

        # A latch call in an enclosing function does protect a write in a nested
        # one, so guarded ancestors are carried down.
        def visit(node: ast.AST, guarded: bool) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, _FUNC):
                    ordinal = seen.get(child.name, 0)
                    seen[child.name] = ordinal + 1
                    here = guarded or _calls_latch(child)
                    if _tables_written(child, py.parent, module_sql) and not here:
                        unbound.append(f"{rel.as_posix()}::{child.name}#{ordinal}")
                    visit(child, here)
                else:
                    visit(child, guarded)

        visit(tree, False)
    return tuple(sorted(set(unbound)))


def _read_baseline() -> set[str]:
    if not BASELINE_PATH.exists():
        return set()
    return {
        line.strip()
        for line in BASELINE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def test_no_new_unbound_financial_writes():
    found = set(find_unbound_writes())
    baseline = _read_baseline()

    new = sorted(found - baseline)
    assert not new, (
        f"{len(new)} financial write path(s) are not bound by the autonomy latch.\n"
        "A write that cannot be stopped is the defect this gate exists to prevent.\n"
        "Call require_autonomy(cursor, '<action>') on the same cursor as the write:\n\n"
        + "\n".join(f"  {p}" for p in new)
    )


def test_baseline_has_no_stale_entries():
    """A baseline full of paths that no longer exist stops meaning anything."""
    found = set(find_unbound_writes())
    stale = sorted(_read_baseline() - found)
    assert not stale, (
        f"{len(stale)} baseline entr(ies) no longer match an unbound write.\n"
        "If you bound or deleted these, remove them from the baseline — the "
        "ratchet only holds if it shrinks:\n\n" + "\n".join(f"  {p}" for p in stale)
    )


def test_detector_actually_detects(tmp_path):
    """Control: a detector that silently matched nothing would pass both gates
    above and read as though the estate were clean.

    Anchored on a synthetic file rather than a real unbound path, because every
    real anchor stops being unbound the moment someone fixes it — which is the
    goal, and would otherwise break this test as a reward for progress.
    """
    (tmp_path / "probe.py").write_text(
        "def writes_without_the_latch(cur):\n"
        "    cur.execute('INSERT INTO vault_forced_credits (id) VALUES (1)')\n",
        encoding="utf-8",
    )
    found = find_unbound_writes.__wrapped__(tmp_path)
    assert any("writes_without_the_latch" in p for p in found), "detector found nothing"


def test_detector_treats_a_latch_call_as_binding(tmp_path):
    """The other half: it must not flag a write that IS bound."""
    (tmp_path / "probe.py").write_text(
        "def writes_with_the_latch(cur):\n"
        "    require_autonomy(cur, 'x')\n"
        "    cur.execute('INSERT INTO vault_forced_credits (id) VALUES (1)')\n",
        encoding="utf-8",
    )
    found = find_unbound_writes.__wrapped__(tmp_path)
    assert not found, f"flagged a latch-bound write: {found}"


def test_detector_sees_sql_server_dialect_writes(tmp_path):
    """Bracketed, quoted and MERGE writes are writes: the T-SQL port must not
    let a financial write slip past the gate by changing its quoting."""
    (tmp_path / "probe.py").write_text(
        "def bracketed(cur):\n"
        "    cur.execute('UPDATE [dbo].[TreasuryTransfers] SET Status = ?')\n"
        "def quoted(cur):\n"
        "    cur.execute('INSERT INTO dbo.\"BankAccountPairings\" (Id) VALUES (?)')\n"
        "def merged(cur):\n"
        "    cur.execute('MERGE dbo.linked_bank_accounts WITH (HOLDLOCK) AS t USING s ON 1=0')\n"
        "def not_financial(cur):\n"
        "    cur.execute('MERGE dbo.[CardRecords] AS t USING s ON 1=0')\n",
        encoding="utf-8",
    )
    found = find_unbound_writes.__wrapped__(tmp_path)
    assert set(found) == {
        "probe.py::bracketed#0",
        "probe.py::quoted#0",
        "probe.py::merged#0",
    }


def test_detector_follows_sql_moved_out_of_the_function(tmp_path):
    """Moving the SQL text to a catalog, a module constant or a sibling module
    does not stop it being a write; the gate must still see it."""
    (tmp_path / "main_pool_catalog.json").write_text(
        json.dumps(
            {
                "CRM_1": {"sql": "UPDATE p SET status = 1 FROM crm.crm_payments AS p"},
                "CRM_2": {"sql": "SELECT 1 FROM crm.crm_payments"},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "store.py").write_text(
        'INSERT_TX = "INSERT INTO dbo.transactions (id) VALUES (?)"\n',
        encoding="utf-8",
    )
    (tmp_path / "probe.py").write_text(
        "from store import INSERT_TX\n"
        'LOCAL = "UPDATE [dbo].[vaults] SET x = ?"\n'
        "def via_catalog(conn):\n"
        "    conn.execute(*main_query('CRM_1', (), ()))\n"
        "def catalog_read(conn):\n"
        "    conn.fetch(*main_query('CRM_2', (), ()))\n"
        "def via_import(conn):\n"
        "    conn.execute(INSERT_TX)\n"
        "def via_local(conn):\n"
        "    conn.execute(LOCAL)\n",
        encoding="utf-8",
    )
    found = find_unbound_writes.__wrapped__(tmp_path)
    assert set(found) == {
        "probe.py::via_catalog#0",
        "probe.py::via_import#0",
        "probe.py::via_local#0",
    }


def test_repeated_function_names_get_distinct_keys():
    """services/crm-portal/app.py defines ``_q`` 96 times, three of which write.

    Keyed on name alone they collapse to one entry, and binding a single one
    would clear the baseline for all three — the gate would go green with two
    unbound writes still live.
    """
    q_keys = [
        p
        for p in find_unbound_writes()
        if p.startswith("services/crm-portal/app.py::_q#")
    ]
    assert len(q_keys) == len(set(q_keys))
    assert len(q_keys) > 1, "expected several distinct _q writers, keys are collapsing"


if __name__ == "__main__":
    paths = find_unbound_writes()
    if "--update-baseline" in sys.argv:
        BASELINE_PATH.write_text(
            "# Financial write paths not yet bound by the autonomy latch.\n"
            "# This list may only shrink. See tests/test_financial_writes_are_latch_bound.py\n"
            + "\n".join(paths)
            + "\n",
            encoding="utf-8",
        )
        print(f"baseline written: {len(paths)} unbound paths")
    else:
        for p in paths:
            print(p)
        print(f"\n{len(paths)} unbound financial write paths")

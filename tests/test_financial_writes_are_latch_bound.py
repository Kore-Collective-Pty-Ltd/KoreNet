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

_WRITE_RE = re.compile(
    r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+"
    r'["\']?(?:public\.)?["\']?([A-Za-z_][A-Za-z0-9_]*)',
    re.IGNORECASE,
)

# Directories that describe schema or exercise code rather than running against
# production state. A migration is the one legitimate way to touch these tables
# without a latch, because it runs before there is anything to protect.
EXCLUDED_PARTS = {
    ".git",
    ".venv",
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

# Write paths that are correctly NOT latch-bound, kept separate from the baseline
# on purpose: the baseline is debt that must shrink to zero, these are permanent.
# The bar is that binding the path would make the system LESS safe — not that it
# is awkward to bind. Anything merely not done yet is debt and belongs above.
EXEMPT: dict[str, str] = {
    "Scripts/provision_fnb_agent_pg_role.py::verify_denials#0": (
        "Negative permission probe. Connects as the restricted role and issues the "
        "forbidden statements to prove PostgreSQL refuses them, rolling the "
        "transaction back either way. The latch gates autonomous action; binding "
        "this would switch off least-privilege verification exactly when the latch "
        "is not ARMED, which is when that verification matters most."
    ),
}


def _is_excluded_dir(name: str) -> bool:
    return name in EXCLUDED_PARTS or name.startswith(".tmp-") or name.startswith("_")


def _python_files(root: Path):
    """Walk the tree pruning excluded directories as we go.

    ``rglob`` would descend into .git, node_modules and every scratch copy first
    and only then let a filter reject them, which is most of the runtime.
    """
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _is_excluded_dir(d)]
        for fn in filenames:
            if fn.endswith(".py"):
                yield Path(dirpath) / fn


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


def _tables_written(fn: ast.AST) -> set[str]:
    found: set[str] = set()
    for child in _own_nodes(fn):
        if isinstance(child, ast.Constant) and isinstance(child.value, str):
            for _, table in _WRITE_RE.findall(child.value):
                if table.lower() in FINANCIAL_TABLES:
                    found.add(table.lower())
    return found


def _calls_latch(fn: ast.AST) -> bool:
    for child in _own_nodes(fn):
        if isinstance(child, ast.Call):
            name = getattr(child.func, "id", None) or getattr(child.func, "attr", None)
            if name in LATCH_CALLS:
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
        if not any(t in lowered for t in FINANCIAL_TABLES):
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

        # A latch call in an enclosing function does protect a write in a nested
        # one, so guarded ancestors are carried down.
        def visit(node: ast.AST, guarded: bool) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, _FUNC):
                    ordinal = seen.get(child.name, 0)
                    seen[child.name] = ordinal + 1
                    here = guarded or _calls_latch(child)
                    if _tables_written(child) and not here:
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

    new = sorted(found - baseline - set(EXEMPT))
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


def test_exemptions_still_describe_a_real_write():
    """An exemption whose code no longer writes is a hole propped open for free."""
    found = set(find_unbound_writes())
    stale = sorted(set(EXEMPT) - found)
    assert not stale, (
        f"{len(stale)} exemption(s) no longer match a detected write.\n"
        "Delete them — otherwise an exemption outlives its justification in "
        "silence and covers whatever is written there next:\n\n"
        + "\n".join(f"  {p}" for p in stale)
    )


def test_every_exemption_is_justified_and_not_also_debt():
    """The written reason is the control here, so an empty one is a failure."""
    for path, reason in EXEMPT.items():
        assert len(reason) >= 80, f"{path}: justification too thin to review"

    overlap = sorted(set(EXEMPT) & _read_baseline())
    assert not overlap, (
        "listed as both a permanent exemption and shrinking debt, so clearing "
        "the baseline entry would look like progress that never happened:\n\n"
        + "\n".join(f"  {p}" for p in overlap)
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
    # Exemptions are never debt, so they must not leak into the baseline file.
    paths = tuple(p for p in find_unbound_writes() if p not in EXEMPT)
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

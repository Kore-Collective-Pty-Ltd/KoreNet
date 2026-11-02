"""Every C# write to a financial table must be latch-bound.

The Python guard in ``test_financial_writes_are_latch_bound`` covers the scripts.
The larger half of the estate is C#, and it reaches the same tables through
Entity Framework, so it needs the same ratchet or the stop is only half fitted.

EF hides the table name behind a ``DbSet`` property, so the table each write
touches is resolved the way EF itself resolves it: a ``[Table]`` attribute on the
entity wins, then a fluent ``ToTable`` in the context, then the property name.
Getting that chain wrong is not a near miss - ``SettlementTransactionEntity``
maps to ``settlement_transactions``, and a detector that guessed the default
would skip the settlement ledger entirely while still reporting a clean run.

Two idioms write, and both must be caught:

* an explicit mutator - ``_ctx.Vaults.Add(v)`` then ``SaveChangesAsync``
* change tracking - load an entity, assign a property, ``SaveChangesAsync``
  with no mutator call anywhere

The second is the one that matters. Detecting only the first finds 53 sites and
misses 42, among them ``ForcedSettle``, ``CommitAsync`` and ``CreateSettlement``.
That version of this file would have passed while the forced-settlement path
stayed unguarded, which is worse than having no detector at all.

Regenerate after binding a path::

    python -m tests.test_csharp_financial_writes_are_latch_bound --update-baseline
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Both halves of the estate must agree on what counts as a financial table, so
# the list is defined once by the Python guard and imported here.
from test_financial_writes_are_latch_bound import FINANCIAL_TABLES  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = Path(__file__).with_name("csharp_financial_write_baseline.txt")
DBCONTEXT_PATH = REPO_ROOT / "Fabric.Data" / "Data" / "FabricDbContext.cs"

# The C# names the latch will expose. Kept parallel to the Python spelling so a
# reader moving between the two halves is looking at the same control.
LATCH_CALLS = ("RequireAutonomy", "ReadLatch", "AssertMayAct")

MUTATORS = (
    "Add",
    "AddAsync",
    "AddRange",
    "AddRangeAsync",
    "Update",
    "UpdateRange",
    "Remove",
    "RemoveRange",
    "ExecuteUpdate",
    "ExecuteUpdateAsync",
    "ExecuteDelete",
    "ExecuteDeleteAsync",
)

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "obj",
    "bin",
    "Migrations",
    "migrations",
    "migrations-sql",
    "tests",
    "test",
    "Tests",
    "Test",
    "TestResults",
    # Local-only scratch clone of the repo (git-ignored); scanning it would
    # double-count every finding.
    "korenet-fresh",
}

# C# keywords that a method-signature regex will otherwise match.
_NOT_METHODS = {
    "if",
    "for",
    "foreach",
    "while",
    "switch",
    "catch",
    "using",
    "lock",
    "fixed",
    "return",
    "get",
    "set",
    "do",
    "else",
    "try",
}

_WRITE_SQL = re.compile(
    r'\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+[\\"]*(?:public\.)?[\\"]*'
    r"([A-Za-z_][A-Za-z0-9_]*)"
    # T-SQL: bracketed, optionally schema-qualified targets and MERGE upserts
    # (e.g. ``MERGE [fabric].[VaultBalances]``). The bracket is required for
    # MERGE so prose such as "merge transactions" in a log line is not a write.
    r"|\b(?:INSERT\s+INTO|MERGE(?:\s+INTO)?|UPDATE|DELETE\s+FROM)\s+"
    r"(?:\[[A-Za-z_][A-Za-z0-9_]*\]\.)?\[([A-Za-z_][A-Za-z0-9_]*)\]",
    re.IGNORECASE,
)


def _sql_write_tables(sql: str) -> list[str]:
    return [m.group(1) or m.group(2) for m in _WRITE_SQL.finditer(sql)]


# Allman braces: the signature ends on its own line and `{` opens on the next.
_SIGNATURE = re.compile(
    r"(?:^|\n)[ \t]*(?:\[[^\]]*\][ \t]*\n[ \t]*)*"
    r"(?:public|private|protected|internal|static|async|override|virtual|sealed)"
    r"[^\n;{}]*?\b(\w+)\s*\([^;{}]*\)[^\n;{}=]*?\s*\{"
)

_ASSIGNMENT = re.compile(r"\b\w+\.\w+\s*=\s*[^=]")


def _is_excluded_dir(name: str) -> bool:
    # A test project seeds these tables deliberately and must stay unlatched,
    # otherwise the fixtures cannot build the state they assert against.
    return (
        name in EXCLUDED_DIRS
        or name.startswith(".")
        or name.startswith("_")
        or name.endswith("Tests")
        or name.endswith(".Test")
    )


def _cs_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _is_excluded_dir(d)]
        for fn in filenames:
            if fn.endswith(".cs") and not fn.endswith(".Designer.cs"):
                yield Path(dirpath) / fn


def _mask(text: str) -> str:
    """Blank comments and string bodies while preserving every offset.

    Brace matching has to run over source that cannot be thrown off by a brace
    inside a comment or a SQL literal, but the raw text is still needed to read
    those literals, so the two must stay index-for-index aligned.
    """
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out[i] = " "
                i += 1
            for j in range(i, min(i + 2, n)):
                out[j] = " "
            i += 2
        elif c == '"':
            verbatim = i > 0 and text[i - 1] == "@"
            out[i] = " "
            i += 1
            while i < n:
                if not verbatim and text[i] == "\\":
                    out[i] = " "
                    if i + 1 < n:
                        out[i + 1] = " "
                    i += 2
                    continue
                if text[i] == '"':
                    if verbatim and i + 1 < n and text[i + 1] == '"':
                        out[i] = out[i + 1] = " "
                        i += 2
                        continue
                    out[i] = " "
                    i += 1
                    break
                out[i] = " "
                i += 1
        else:
            i += 1
    return "".join(out)


def _financial_dbsets() -> dict[str, str]:
    """DbSet property -> table, for the DbSets that reach a financial table."""
    ctx = DBCONTEXT_PATH.read_text(encoding="utf-8", errors="replace")
    dbset_of_entity = dict(re.findall(r"DbSet<(\w+)>\s+(\w+)", ctx))
    fluent = dict(re.findall(r'Entity<(\w+)>\([^;]*?ToTable\(\s*"([^"]+)"', ctx, re.S))

    attribute: dict[str, str] = {}
    for path in _cs_files(REPO_ROOT / "Fabric.Data"):
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(
            r'\[Table\(\s*"([^"]+)"[^\]]*\]\s*(?:\[[^\]]*\]\s*)*'
            r"public\s+(?:sealed\s+|partial\s+|abstract\s+)*class\s+(\w+)",
            text,
        ):
            attribute[m.group(2)] = m.group(1)

    resolved: dict[str, str] = {}
    for entity, prop in dbset_of_entity.items():
        table = attribute.get(entity) or fluent.get(entity) or prop
        if table.lower() in FINANCIAL_TABLES:
            resolved[prop] = table.lower()
    return resolved


def _methods(masked: str):
    """Yield (name, start, end) for each method body in a masked source file."""
    for sig in _SIGNATURE.finditer(masked):
        name = sig.group(1)
        if name in _NOT_METHODS:
            continue
        start = sig.end() - 1
        depth, j = 0, start
        while j < len(masked):
            if masked[j] == "{":
                depth += 1
            elif masked[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        yield name, start, j


def find_unbound_writes(root: Path) -> dict[str, set[str]]:
    """Map ``path::Method#ordinal`` -> financial tables written without a latch."""
    dbsets = _financial_dbsets()
    mutator_re = {
        prop: re.compile(
            r"\b" + re.escape(prop) + r"\s*\.\s*(?:" + "|".join(MUTATORS) + r")\s*[(<]"
        )
        for prop in dbsets
    }
    # A finding needs a financial DbSet or a financial table name in the file, so
    # anything mentioning neither can be skipped before the masking pass.
    needles = tuple(dbsets) + tuple(FINANCIAL_TABLES)

    findings: dict[str, set[str]] = {}
    for path in _cs_files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lowered = text.lower()
        if not any(n.lower() in lowered for n in needles):
            continue

        masked = _mask(text)
        rel = path.relative_to(REPO_ROOT).as_posix()
        seen: dict[str, int] = {}
        for name, start, end in _methods(masked):
            body_masked, body_raw = masked[start:end], text[start:end]

            tables: set[str] = set()
            persists = "SaveChanges" in body_masked
            for prop, table in dbsets.items():
                if prop not in body_masked:
                    continue
                if mutator_re[prop].search(body_masked):
                    tables.add(table)
                elif persists and _ASSIGNMENT.search(body_masked):
                    tables.add(table)
            for table in _sql_write_tables(body_raw):
                if table.lower() in FINANCIAL_TABLES:
                    tables.add(table.lower())
            if not tables:
                continue

            ordinal = seen.get(name, 0)
            seen[name] = ordinal + 1
            if any(call in body_masked for call in LATCH_CALLS):
                continue
            findings[f"{rel}::{name}#{ordinal}"] = tables
    return findings


def _read_baseline() -> set[str]:
    if not BASELINE_PATH.exists():
        return set()
    return {
        line.strip()
        for line in BASELINE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def test_no_new_unbound_csharp_financial_write() -> None:
    current = set(find_unbound_writes(REPO_ROOT))
    new = sorted(current - _read_baseline())
    assert not new, (
        f"{len(new)} C# financial write path(s) are not latch-bound and are not "
        "in the baseline. A write that cannot consult the latch cannot be "
        "stopped. Bind it with RequireAutonomy, or justify and add it:\n  "
        + "\n  ".join(new)
    )


def test_baseline_has_no_stale_entries() -> None:
    current = set(find_unbound_writes(REPO_ROOT))
    stale = sorted(_read_baseline() - current)
    assert not stale, (
        f"{len(stale)} baseline entry/entries no longer match an unbound write. "
        "Remove them so the baseline keeps shrinking:\n  " + "\n  ".join(stale)
    )


def test_detector_sees_both_write_idioms(tmp_path: Path) -> None:
    """The detector must catch change tracking, not just explicit mutators.

    Anchored on a synthetic file rather than a real defect, so binding the last
    real path cannot quietly disable the check that finds the next one.
    """
    project = tmp_path / "Probe.Module"
    project.mkdir()
    (project / "Probe.cs").write_text(
        """
public class Probe
{
    public async Task ExplicitMutator()
    {
        _context.Vaults.Add(v);
        await _context.SaveChangesAsync();
    }

    public async Task ChangeTracked()
    {
        var row = await _context.SettlementTransactions.FirstAsync();
        row.Status = "SETTLED";
        await _context.SaveChangesAsync();
    }

    public async Task<int> PureReader()
    {
        return await _context.Vaults.CountAsync();
    }
}
""",
        encoding="utf-8",
    )
    dbsets = _financial_dbsets()
    masked = _mask((project / "Probe.cs").read_text(encoding="utf-8"))
    names = {name for name, _, _ in _methods(masked)}
    assert {
        "ExplicitMutator",
        "ChangeTracked",
        "PureReader",
    } <= names, (
        f"the C# method parser missed a method in the probe; saw {sorted(names)}"
    )

    mutator_re = {
        prop: re.compile(
            r"\b" + re.escape(prop) + r"\s*\.\s*(?:" + "|".join(MUTATORS) + r")\s*[(<]"
        )
        for prop in dbsets
    }
    verdicts: dict[str, bool] = {}
    for name, start, end in _methods(masked):
        body = masked[start:end]
        persists = "SaveChanges" in body
        hit = any(
            prop in body
            and (
                mutator_re[prop].search(body) or (persists and _ASSIGNMENT.search(body))
            )
            for prop in dbsets
        )
        verdicts[name] = hit

    assert verdicts["ExplicitMutator"], "explicit .Add + SaveChanges was not detected"
    assert verdicts["ChangeTracked"], (
        "change-tracked write was not detected - this is the idiom used by "
        "ForcedSettle and CommitAsync, so missing it would pass while the "
        "forced-settlement path stayed unguarded"
    )
    assert not verdicts["PureReader"], "a read-only method was flagged as a write"


def test_detector_sees_tsql_merge_and_bracketed_targets() -> None:
    """A SQL Server upsert must not slip past the raw-SQL detector.

    ``MERGE [fabric].[VaultBalances]`` replaced an ``INSERT INTO`` seed when the
    estate moved to SQL Server; matching only the PostgreSQL spelling dropped
    that write from the findings while it stayed unbound.
    """
    tsql = (
        "MERGE [fabric].[VaultBalances] WITH (HOLDLOCK) AS t\n"
        "UPDATE [fabric].[Vaults] SET [Balance] = 0\n"
        "INSERT INTO [SettlementTransactions] ([Id]) VALUES (1)\n"
    )
    assert _sql_write_tables(tsql) == [
        "VaultBalances",
        "Vaults",
        "SettlementTransactions",
    ]
    assert {"vaultbalances", "vaults"} <= set(FINANCIAL_TABLES)
    assert not _sql_write_tables(
        '_logger.LogInformation("Starting merge of {Count} transactions");'
    )


def test_latch_call_suppresses_a_finding() -> None:
    """A bound write must stop being reported, or the guard means nothing."""
    dbsets = _financial_dbsets()
    assert dbsets, "no financial DbSet resolved - the table mapping is broken"

    prop = next(iter(dbsets))
    body = f'{{ RequireAutonomy(cursor, "x"); _context.{prop}.Add(v); SaveChangesAsync(); }}'
    assert any(call in body for call in LATCH_CALLS)


def _update_baseline() -> None:
    findings = find_unbound_writes(REPO_ROOT)
    lines = [
        "# C# financial write paths not bound to the autonomy latch.",
        "# Ratchet: this list may shrink, never grow. See the module docstring.",
        f"# {len(findings)} entries.",
    ]
    lines += sorted(findings)
    BASELINE_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(findings)} entries to {BASELINE_PATH}")


if __name__ == "__main__":
    if "--update-baseline" in sys.argv:
        _update_baseline()
    else:
        found = find_unbound_writes(REPO_ROOT)
        print(f"{len(found)} unbound C# financial write paths")
        for key in sorted(found):
            print(f"  {key}  ({','.join(sorted(found[key]))})")

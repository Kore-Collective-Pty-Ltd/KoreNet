"""Guard against reporting a returned row id as if it were a row count.

`fetchval()` returns the first column of the first row, so pairing it with a
`RETURNING` clause yields an id - which was then reported as items_processed,
i.e. a cycle claiming "12345 rows changed" when it had changed one.
"""

from __future__ import annotations

import re
from pathlib import Path

ORCHESTRATOR = (
    Path(__file__).resolve().parents[1]
    / "korenet_infrastructure"
    / "orchestration"
    / "sovereign_stack_unified_orchestrator.py"
)

# A fetchval call plus the SQL literal that follows it.
_FETCHVAL_CALL = re.compile(r"fetchval\(\s*\"{3}(?P<sql>.*?)\"{3}", re.S)


def test_no_fetchval_paired_with_returning() -> None:
    source = ORCHESTRATOR.read_text(encoding="utf-8")
    offenders = [
        m.group("sql").strip().splitlines()[0][:70]
        for m in _FETCHVAL_CALL.finditer(source)
        if re.search(r"\bRETURNING\b", m.group("sql"), re.I)
    ]
    assert not offenders, (
        "fetchval() with RETURNING returns the first id, not a count. "
        "Use fetch() and len(). Offending statements: " + "; ".join(offenders)
    )


def test_counts_come_from_len_of_fetch() -> None:
    """The two repaired cycles must derive their counts from fetch() results."""
    source = ORCHESTRATOR.read_text(encoding="utf-8")
    assert "result.items_processed = len(merged_rows)" in source
    assert "repaired = len(repaired_rows)" in source

"""Source contract: a transaction store that never answered is not a "not found".

``QueryTransactionStoreAsync`` maps the HTTP response to a status pair. Mapping every
non-2xx to ``NOT_FOUND`` makes a 500 or 503 indistinguishable from the store genuinely
reporting that the transaction is absent, and the calling phase then counts the query as
a completed phase toward ``AllPhasesComplete``.

Only a 404 is a real negative answer. Anything else is ``ERROR`` and must not count.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SERVICES = Path(__file__).resolve().parents[1] / "Common.Fabric" / "Services"

ANSWERED_GUARD = (
    "var answered = resp.IsSuccessStatusCode "
    "|| resp.StatusCode == System.Net.HttpStatusCode.NotFound;"
)
CALL_GUARD = 'if (txResult.CoreStatus != "ERROR") completedPhases++;'

# The sources are not all valid UTF-8; latin-1 round-trips every byte.
ENCODING = "latin-1"

QUERY_RETURN = re.compile(
    r"return new TransactionStoreQueryResult\(uetr, resp\.IsSuccessStatusCode,"
)
UNCONDITIONAL_CALL = re.compile(
    r'phases\.Add\(\$"TX_STORE:\{\(txResult\.Found[^\n]*\);\s*\n\s*completedPhases\+\+;'
)


def _orchestrators() -> list[Path]:
    found = [
        p
        for p in SERVICES.rglob("*.cs")
        if "ExecuteComprehensiveGlobalOrchestrationAsync"
        in p.read_text(encoding=ENCODING)
    ]
    assert found, "no comprehensive orchestrators found"
    return sorted(found)


ORCHESTRATORS = _orchestrators()
IDS = [p.name for p in ORCHESTRATORS]


def test_every_orchestrator_is_covered() -> None:
    assert len(ORCHESTRATORS) == 71


@pytest.mark.parametrize("path", ORCHESTRATORS, ids=IDS)
def test_transport_failure_is_not_reported_as_not_found(path: Path) -> None:
    source = path.read_text(encoding=ENCODING)
    if not QUERY_RETURN.search(source):
        pytest.skip(f"{path.name} has no transaction store query")
    assert (
        ANSWERED_GUARD in source
    ), f"{path.name} maps every non-2xx to NOT_FOUND; a 503 is not a negative answer"
    assert '? "POSTED" : (answered ? "NOT_FOUND" : "ERROR")' in source
    assert '? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR")' in source


@pytest.mark.parametrize("path", ORCHESTRATORS, ids=IDS)
def test_unanswered_query_does_not_count_as_a_completed_phase(path: Path) -> None:
    source = path.read_text(encoding=ENCODING)
    assert not UNCONDITIONAL_CALL.search(source), (
        f"{path.name} counts the transaction store phase complete "
        f"even when the store never answered"
    )
    assert CALL_GUARD in source


def test_no_orchestrator_still_uses_the_bare_not_found_mapping() -> None:
    offenders = [
        p.name
        for p in ORCHESTRATORS
        if '? "POSTED" : "NOT_FOUND"' in p.read_text(encoding=ENCODING)
    ]
    assert offenders == []

"""A CRM update handler must not overwrite columns its caller never sends.

Two live defects came from this shape: the vault Lock/Unlock buttons zeroed
`balance` (496406dd) and beneficiary saves nulled `beneficial_holder`
(80b724c6). Both were silent — the write succeeded and nothing warned.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

import pytest

SERVICE = Path(__file__).resolve().parents[1] / "services" / "crm-portal"
APP = SERVICE / "app.py"
TEMPLATE = SERVICE / "templates" / "index.html"

FINANCIAL = re.compile(r"balance|amount|limit|total|value|fee|rate|principal|interest", re.I)


def _handlers() -> list[dict]:
    """Flask update routes whose SQL writes a fixed list of columns."""
    app = APP.read_text(encoding="utf-8")
    found = []
    for m in re.finditer(
        r'@app\.route\("(/api/[^"]+)",\s*methods=\[([^\]]+)\]\)\s*\ndef (\w+)', app
    ):
        route, methods = m.group(1), m.group(2)
        if "PUT" not in methods and "PATCH" not in methods:
            continue
        body = app[m.start() : m.start() + 3500]
        stmt = re.search(r"UPDATE (\w+) SET(.*?)WHERE", body, re.S)
        if not stmt:
            continue
        columns = re.findall(r"(\w+)=\$\d+", stmt.group(2))
        if len(columns) < 3:
            continue
        found.append(
            {
                "route": route,
                # The api() helper prepends /api; callers never include it.
                "key": re.sub(r"<[^>]+>", "*", route[len("/api") :]).rstrip("/"),
                "method": "PUT" if "PUT" in methods else "PATCH",
                "line": app[: m.start()].count("\n") + 1,
                "table": stmt.group(1),
                "columns": columns,
            }
        )
    return found


def _callers() -> dict[tuple[str, str], list[tuple[int, set[str]]]]:
    template = TEMPLATE.read_text(encoding="utf-8")
    found: dict[tuple[str, str], list[tuple[int, set[str]]]] = defaultdict(list)
    for m in re.finditer(
        r"api\(\s*[`'\"]([^`'\"]+)[`'\"]\s*,\s*\{method:'(PUT|PATCH)'", template
    ):
        key = re.sub(r"\$\{[^}]+\}", "*", m.group(1)).split("?")[0].rstrip("/")
        segment = template[m.start() : m.start() + 2500]
        cut = segment.find("})}")
        payload = segment[: cut + 3] if cut > 0 else segment[:1500]
        keys = set(re.findall(r"(\w+)\s*:", payload))
        # Shorthand properties ({bic}) are sent even though there is no colon.
        keys |= set(re.findall(r"[{,]\s*(\w+)\s*(?=[,}])", payload))
        found[(key, m.group(2))].append((template[: m.start()].count("\n") + 1, keys - {"method", "body", "headers"}))
    return found


def test_parser_still_pairs_handlers_with_callers():
    """Without this the suite passes by finding nothing.

    A stale route prefix silently dropped every pairing once already, which
    made the audit report a clean result against known-broken code.
    """
    handlers, callers = _handlers(), _callers()
    assert handlers, "no update handlers parsed from app.py"
    assert callers, "no PUT/PATCH callers parsed from index.html"
    paired = [h for h in handlers if callers.get((h["key"], h["method"]))]
    unpaired = [f"{h['method']} {h['route']}" for h in handlers if h not in paired]
    assert not unpaired, f"handlers no longer matched to any caller: {unpaired}"


def test_no_handler_overwrites_a_column_its_caller_omits():
    callers = _callers()
    offences = []
    for handler in _handlers():
        for line_no, keys in callers.get((handler["key"], handler["method"])):
            missing = [c for c in handler["columns"] if c not in keys]
            if not missing:
                continue
            financial = [c for c in missing if FINANCIAL.search(c)]
            offences.append(
                f"{handler['method']} {handler['route']} (app.py L{handler['line']}, "
                f"{handler['table']}) <- caller at index.html L{line_no} omits {missing}"
                + (f" INCLUDING FINANCIAL {financial}" if financial else "")
            )

    assert not offences, (
        "these handlers write columns the caller never sends, so the stored "
        "values are silently replaced with None/0:\n  " + "\n  ".join(offences)
    )


@pytest.mark.parametrize(
    "route,column",
    [("/api/vaults/<vault_id>", "balance"), ("/api/beneficiaries/<ben_id>", "beneficial_holder")],
)
def test_previously_broken_handlers_stay_fixed(route, column):
    """Named regression guards for the two defects that were live."""
    handlers = {h["route"]: h for h in _handlers()}
    handler = handlers.get(route)
    if handler is None:
        return  # Rewritten to build its SET clause dynamically, which is the fix.
    callers = _callers()
    for _, keys in callers.get((handler["key"], handler["method"])):
        if column in handler["columns"]:
            assert column in keys, f"{route} writes {column} but the caller stopped sending it"

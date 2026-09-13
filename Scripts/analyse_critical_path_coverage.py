#!/usr/bin/env python3
"""Coverage gate for components on a money or authorization path.

G-P1-011 measured 215 of 734 discovered components carrying any test evidence, and
163 deployable components referenced by no CI workflow at all. A deployable
component with no CI reference can diverge from the artifact that is actually
running with nothing in the pipeline detecting it — the mechanism behind this
repository's stale-tag and stub-image incidents.

A uniform coverage target across 734 components would spend most of its effort on
components where drift is an inconvenience. This analyser therefore gates a
**subset**: components whose declared families place them on a money path (value
moves, or a balance/ledger/settlement record changes) or an authorization path
(a decision is made about whether an actor may act). That is the acceptance
criterion for G-P1-011 — "coverage gate enforced for that subset, not globally".

Read-only. It reads ``Scripts/omega_gap_matrix/discovery.json``, produced by
``Scripts/omega_gap_matrix/discover.py``, and never writes to the repository.
It reports; it does not fix, deploy, or move value.

Exit codes
----------
0   critical-path components lacking tests / CI are at or below baseline
1   a baseline was exceeded (regression)
2   the discovery snapshot is missing or unusable (fail closed — a missing
    input must never read as a pass)

Usage
-----
    python Scripts/analyse_critical_path_coverage.py
    python Scripts/analyse_critical_path_coverage.py --json
    python Scripts/analyse_critical_path_coverage.py --report-only --top 50
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DISCOVERY = REPO_ROOT / "Scripts" / "omega_gap_matrix" / "discovery.json"

# ---------------------------------------------------------------------------
# Scope: which families put a component on a money or authorization path.
#
# Family identifiers and names come from discovery.json's own `families` block;
# _validate_family_ids below asserts every id here still exists in the snapshot,
# so a renumbering in discover.py fails loudly instead of silently shrinking the
# gated subset to nothing.
# ---------------------------------------------------------------------------

MONEY_PATH_FAMILIES: dict[str, str] = {
    "F05": "KOREVAULT — custody of balances",
    "F10": "KOREPAY — payment initiation",
    "F38": "TREASURY — treasury positions and movements",
    "F39": "MONETARY LAYER — money supply",
    "F41": "TOKENIZATION — value represented as tokens",
    "F42": "MINTING — creation of units",
    "F44": "LIQUIDITY — funding and rebalancing",
    "F51": "CROSS-CHAIN BRIDGES — value crossing chains",
    "F55": "LEDGER SYNCHRONIZATION — authoritative balance state",
    "F56": "RAILSYNC — rail state reconciliation",
    "F59": "BANK INTEGRATION — instructions reaching a bank",
    "F60": "PAYMENT RAILS — the rails themselves",
    "F61": "ISO 20022 — payment message construction",
    "F62": "SWIFT CONNECTIVITY — interbank messaging",
    "F63": "CLEARING — clearing cycle",
    "F64": "SETTLEMENT — settlement finality",
    "F65": "RECONCILIATION — what the books say happened",
    "F66": "RESERVE MANAGEMENT — backing reserves",
    "F67": "COLLATERAL — pledged value",
    "F86": "BANKING PARTNERS — counterparty banks",
    "F87": "CENTRAL-BANK INTERFACES — RTGS and central-bank rails",
}

AUTHORIZATION_PATH_FAMILIES: dict[str, str] = {
    "F04": "KOREID — identity issuance",
    "F11": "KOREAUTH — authentication and authorization",
    "F13": "KORECOMPLIANCE — compliance gating",
    "F58": "UV VERIFICATION — verification of an assertion",
    "F69": "SSI / VERIFIABLE CREDENTIALS — credential validity",
    "F70": "SECURITY — security controls",
    "F71": "IDENTITY SECURITY — identity assurance",
    "F72": "KEY MANAGEMENT — the keys that authorize",
    "F73": "HSM — hardware-held signing authority",
    "F74": "POST-QUANTUM SECURITY — signature/exchange primitives",
    "F75": "ZERO TRUST — request-level trust decisions",
    "F99": "AML / CFT / SANCTIONS — screening decisions",
}

CRITICAL_FAMILIES = frozenset(MONEY_PATH_FAMILIES) | frozenset(
    AUTHORIZATION_PATH_FAMILIES
)

# ---------------------------------------------------------------------------
# Baselines. These are a RATCHET: they may only ever DECREASE.
#
# Measured 2026-09-13 against two independent discovery snapshots — the copy on
# origin/main (726 components) and the locally regenerated copy (734 components).
# Both produced identical critical-path counts, so these are not an artifact of
# one scan:
#
#     critical-path components            206 / 207
#     ... without any test evidence       147   (both snapshots)
#     ... not referenced by any workflow   100   (both snapshots)
#
# Raising either number is a regression in the exact dimension this gate exists
# to prevent. Lower them as components are covered; never raise them.
# ---------------------------------------------------------------------------

BASELINE_CRITICAL_WITHOUT_TESTS = 147
BASELINE_CRITICAL_WITHOUT_CI = 100

# A selector bug that matched nothing would make the gate pass vacuously while
# measuring an empty set. Below this floor the result is treated as unusable.
MINIMUM_EXPECTED_CRITICAL_COMPONENTS = 150

DEFAULT_TOP_N = 20


class DiscoveryUnavailable(RuntimeError):
    """The discovery snapshot is missing, unreadable, or the wrong shape."""


def load_discovery(path: Path) -> dict[str, Any]:
    """Load a discovery snapshot, failing closed on anything unusable."""
    if not path.is_file():
        raise DiscoveryUnavailable(
            f"discovery snapshot not found at {path}. It is gitignored and "
            "regenerated on demand — run: python Scripts/omega_gap_matrix/discover.py"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DiscoveryUnavailable(f"discovery snapshot at {path} is unreadable: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("components"), list):
        raise DiscoveryUnavailable(
            f"discovery snapshot at {path} has no 'components' list; it was not "
            "produced by Scripts/omega_gap_matrix/discover.py"
        )
    return data


def _validate_family_ids(discovery: dict[str, Any]) -> list[str]:
    """Family ids in this module that the snapshot no longer knows about."""
    known = set(discovery.get("families") or {})
    if not known:
        return []
    return sorted(CRITICAL_FAMILIES - known)


def _families_of(component: dict[str, Any]) -> set[str]:
    """All declared families, not just the primary one.

    A component whose primary family is DEVELOPER PLATFORM but which also
    declares SETTLEMENT is still on the money path. Selecting on the primary
    family alone dropped 17 such components from the subset.
    """
    return set(component.get("families") or [])


def classify(component: dict[str, Any]) -> str | None:
    """``money``, ``authorization``, ``both``, or ``None`` if out of scope."""
    families = _families_of(component)
    money = bool(families & frozenset(MONEY_PATH_FAMILIES))
    auth = bool(families & frozenset(AUTHORIZATION_PATH_FAMILIES))
    if money and auth:
        return "both"
    if money:
        return "money"
    if auth:
        return "authorization"
    return None


def select_critical(components: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Components on a money or authorization path, with their classification."""
    selected = []
    for component in components:
        path_kind = classify(component)
        if path_kind is None:
            continue
        enriched = dict(component)
        enriched["pathKind"] = path_kind
        selected.append(enriched)
    selected.sort(key=lambda c: c["componentId"])
    return selected


def priority_score(component: dict[str, Any]) -> int:
    """Rank an untested critical-path component by how badly drift would hurt.

    Weighted, in order, by:
      * deployable AND absent from CI — the artifact can diverge from source
        with nothing detecting it. This is the failure this gap describes.
      * deployable at all — something ships from it.
      * absent from CI — no pipeline observes it.
      * source-file count, capped — blast radius, as a bounded tie-break so one
        very large component cannot outrank a genuinely undetectable one.
      * on both a money and an authorization path.
    """
    deployable = bool(component.get("deployable"))
    in_ci = bool(component.get("referencedInCi"))
    score = 0
    if deployable and not in_ci:
        score += 100
    if deployable:
        score += 40
    if not in_ci:
        score += 20
    score += min(int(component.get("sourceFiles") or 0), 50)
    if component.get("pathKind") == "both":
        score += 15
    return score


def _summarise(components: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "components": len(components),
        "withTests": sum(1 for c in components if c.get("hasTests")),
        "withoutTests": sum(1 for c in components if not c.get("hasTests")),
        "referencedInCi": sum(1 for c in components if c.get("referencedInCi")),
        "notReferencedInCi": sum(
            1 for c in components if not c.get("referencedInCi")
        ),
        "deployable": sum(1 for c in components if c.get("deployable")),
        "deployableWithoutCi": sum(
            1
            for c in components
            if c.get("deployable") and not c.get("referencedInCi")
        ),
        "withoutTestsAndWithoutCi": sum(
            1
            for c in components
            if not c.get("hasTests") and not c.get("referencedInCi")
        ),
    }


def build_report(discovery: dict[str, Any], top_n: int = DEFAULT_TOP_N) -> dict[str, Any]:
    """The full read-only assessment. No side effects."""
    components = discovery["components"]
    critical = select_critical(components)

    money_untested = [
        c
        for c in critical
        if c["pathKind"] in ("money", "both") and not c.get("hasTests")
    ]
    money_untested.sort(
        key=lambda c: (
            -priority_score(c),
            -int(c.get("sourceFiles") or 0),
            c["componentId"],
        )
    )

    per_family = {}
    for family_id in sorted(CRITICAL_FAMILIES):
        members = [c for c in components if family_id in _families_of(c)]
        if not members:
            continue
        name = (discovery.get("families") or {}).get(family_id, {}).get(
            "familyName", family_id
        )
        per_family[family_id] = {
            "familyName": name,
            "pathKind": "money" if family_id in MONEY_PATH_FAMILIES else "authorization",
            **_summarise(members),
        }

    critical_summary = _summarise(critical)
    return {
        "generatedFrom": discovery.get("componentCount"),
        "unknownFamilyIds": _validate_family_ids(discovery),
        "global": _summarise(components),
        "critical": critical_summary,
        "byPathKind": {
            kind: _summarise([c for c in critical if c["pathKind"] == kind])
            for kind in ("money", "authorization", "both")
        },
        "byFamily": per_family,
        "baselines": {
            "criticalWithoutTests": BASELINE_CRITICAL_WITHOUT_TESTS,
            "criticalWithoutCi": BASELINE_CRITICAL_WITHOUT_CI,
        },
        "topMoneyPathWithoutTests": [
            {
                "rank": index,
                "componentId": c["componentId"],
                "componentName": c["componentName"],
                "path": c["path"],
                "primaryFamily": c.get("primaryFamily"),
                "primaryFamilyName": c.get("primaryFamilyName"),
                "sourceFiles": c.get("sourceFiles"),
                "deployable": bool(c.get("deployable")),
                "referencedInCi": bool(c.get("referencedInCi")),
                "priorityScore": priority_score(c),
            }
            for index, c in enumerate(money_untested[:top_n], start=1)
        ],
        "moneyPathWithoutTestsTotal": len(money_untested),
    }


def evaluate(report: dict[str, Any]) -> list[str]:
    """Gate failures, as human-readable reasons. Empty means the gate passes."""
    failures: list[str] = []
    critical = report["critical"]

    if report["unknownFamilyIds"]:
        failures.append(
            "family ids no longer present in the discovery snapshot: "
            + ", ".join(report["unknownFamilyIds"])
            + " — the gated subset would silently shrink; reconcile with discover.py"
        )

    if critical["components"] < MINIMUM_EXPECTED_CRITICAL_COMPONENTS:
        failures.append(
            f"only {critical['components']} critical-path components matched "
            f"(expected at least {MINIMUM_EXPECTED_CRITICAL_COMPONENTS}); the "
            "selector or the snapshot is wrong, so this run proves nothing"
        )

    if critical["withoutTests"] > BASELINE_CRITICAL_WITHOUT_TESTS:
        failures.append(
            f"{critical['withoutTests']} money/authorization-path components have no "
            f"test evidence (baseline {BASELINE_CRITICAL_WITHOUT_TESTS}). Add tests "
            "for the new component, or lower the baseline if you covered one."
        )

    if critical["notReferencedInCi"] > BASELINE_CRITICAL_WITHOUT_CI:
        failures.append(
            f"{critical['notReferencedInCi']} money/authorization-path components are "
            f"referenced by no CI workflow (baseline {BASELINE_CRITICAL_WITHOUT_CI}). "
            "An unreferenced deployable component can diverge from its running "
            "artifact undetected."
        )

    return failures


def _render(report: dict[str, Any], failures: list[str]) -> str:
    lines: list[str] = []
    crit = report["critical"]
    glob = report["global"]
    lines.append("Critical-path (money / authorization) coverage")
    lines.append("=" * 62)
    lines.append(
        f"discovered components            {glob['components']:>5}  "
        f"tests {glob['withTests']:>4}  ci {glob['referencedInCi']:>4}"
    )
    lines.append(
        f"on a money/authorization path    {crit['components']:>5}  "
        f"tests {crit['withTests']:>4}  ci {crit['referencedInCi']:>4}"
    )
    lines.append("")
    for kind in ("money", "authorization", "both"):
        k = report["byPathKind"][kind]
        lines.append(
            f"  {kind:<14} n={k['components']:<4} no-tests={k['withoutTests']:<4} "
            f"no-ci={k['notReferencedInCi']:<4} deployable-no-ci={k['deployableWithoutCi']}"
        )
    lines.append("")
    lines.append(
        f"  without tests  {crit['withoutTests']:>4}  (baseline "
        f"{BASELINE_CRITICAL_WITHOUT_TESTS})"
    )
    lines.append(
        f"  without CI     {crit['notReferencedInCi']:>4}  (baseline "
        f"{BASELINE_CRITICAL_WITHOUT_CI})"
    )
    lines.append(
        f"  deployable but unreferenced by CI  {crit['deployableWithoutCi']:>4}"
    )
    lines.append("")
    top = report["topMoneyPathWithoutTests"]
    lines.append(
        f"Top {len(top)} money-path components lacking tests "
        f"(of {report['moneyPathWithoutTestsTotal']}) — sequence work from here:"
    )
    lines.append(
        f"  {'#':>2}  {'id':<9} {'component':<42} {'src':>4} dep ci  score  path"
    )
    for entry in top:
        lines.append(
            f"  {entry['rank']:>2}. {entry['componentId']:<9} "
            f"{entry['componentName'][:42]:<42} {entry['sourceFiles']:>4} "
            f"{'Y' if entry['deployable'] else 'n'}   "
            f"{'Y' if entry['referencedInCi'] else 'n'}  "
            f"{entry['priorityScore']:>5}  {entry['path']}"
        )
    lines.append("")
    if failures:
        lines.append("GATE FAILED:")
        lines.extend(f"  - {reason}" for reason in failures)
    else:
        lines.append("GATE PASSED: no regression against baseline.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--discovery",
        type=Path,
        default=DEFAULT_DISCOVERY,
        help="path to discovery.json (default: Scripts/omega_gap_matrix/discovery.json)",
    )
    parser.add_argument("--json", action="store_true", help="emit the report as JSON")
    parser.add_argument(
        "--top",
        type=int,
        default=DEFAULT_TOP_N,
        help=f"how many prioritised components to list (default {DEFAULT_TOP_N})",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="always exit 0; report without enforcing the baseline",
    )
    args = parser.parse_args(argv)

    try:
        discovery = load_discovery(args.discovery)
    except DiscoveryUnavailable as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = build_report(discovery, top_n=args.top)
    failures = evaluate(report)
    report["gatePassed"] = not failures
    report["failures"] = failures

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_render(report, failures))

    if args.report_only:
        return 0
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

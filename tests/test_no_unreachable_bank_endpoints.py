"""A bank endpoint we cannot reach is not an endpoint.

Two hostnames are wired through this repository as though they were Standard
Bank's API and identity server. Neither resolves::

    api.standardbank.co.za        NXDOMAIN
    identity.standardbank.co.za   NXDOMAIN

Measured 2026-09-22 from a laptop network and again from production cluster
egress ``4.156.232.176``. Two independent networks, so this is not an allowlist
or a split-horizon artefact on our side.

This is the second time. ``api.fnb.co.za`` was invented internally and reached
438 references before anyone questioned it - it sat in ``appsettings.json``, in
Helm values, and in a test that asserted it, which is what locked it in. A
hostname appearing in configuration, in a passing test and in a deployment
manifest is not evidence a bank issued it.

``api.standardbank.com`` is listed separately and is the more dangerous case,
because it *looks* right: it resolves, and it carries a valid DigiCert
certificate whose CN matches. It still serves nothing. It returns an identical
zero-length 404 to every path - including a freshly generated UUID - for POST
as well as GET, with no ``Server`` header, from a bare EC2 instance. It cannot
tell a real path from a random one, so it is not evidence of a gateway. A
certificate proves ownership of a name, not that the host serves an API.

What this guard does NOT do is rewrite the existing references. The suffixes
differ between them (``/open-banking/v3.1`` and others) and may be different
products, so a bulk replace risks pointing a working path at a wrong one. The
existing set is baselined; this only stops it growing.

Regenerate after fixing a path::

    python tests/test_no_unreachable_bank_endpoints.py --update-baseline
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = Path(__file__).with_name("unreachable_bank_endpoint_baseline.txt")

# Hostnames that do not resolve. Each entry records how and when that was
# established, so a reviewer can re-measure rather than trust the list.
UNREACHABLE_HOSTS = {
    "api.standardbank.co.za": "NXDOMAIN 2026-09-22, laptop network and prod egress 4.156.232.176",
    "identity.standardbank.co.za": "NXDOMAIN 2026-09-22",
    # Probed while looking for a correct host. The api.p.<bank> prefix is FNB's
    # convention; Standard Bank has no such host on either TLD. Listed so that a
    # guess made during an investigation cannot later be adopted as fact.
    "api.p.standardbank.co.za": "NXDOMAIN 2026-09-22, probed as a candidate and rejected",
    "api.p.standardbank.com": "NXDOMAIN 2026-09-22, probed as a candidate and rejected",
}

# Resolves, but answers nothing. Separated because the failure mode is different
# and the temptation to adopt it is higher.
SERVES_NO_API = {
    "api.standardbank.com": (
        "2026-09-22: valid DigiCert cert, CN matches, but identical zero-length "
        "404 on every path including a random UUID, POST as well as GET, no "
        "Server header, bare EC2. Does not discriminate, so proves nothing."
    ),
}

# Deliberately NOT listed, and this must stay that way:
#
#   api.fnb.co.za - the ROOT is dead, but
#   https://api.fnb.co.za/apigateway/oauth2/token/v2 is LIVE and answers
#   invalid_client to our credentials. An earlier probe tested only the root and
#   concluded the host was fake; that conclusion was wrong. Listing it here
#   would fail the build against a working bank gateway.
#
#   www.standardbank.co.za / businessonline.standardbank.co.za - both resolve.

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "obj",
    "bin",
    "__pycache__",
    "dist",
    "build",
    "site-packages",
    "_publish",
    "tests",
    "test",
    # Committed ACR build staging copies - duplicates of trees scanned at their
    # canonical location, already excluded by the other fail-closed scanners.
    "build-stage-edge",
    "build-stage-agent",
    "build-stage-fnb",
    # Generated certification snapshots are immutable evidence, not active
    # endpoint configuration. Canonical deployment sources are scanned above.
    "deliverables",
}

SCANNED_SUFFIXES = {".json", ".csv", ".sql", ".py", ".cs", ".ts", ".yaml", ".yml"}


def _is_test_fixture(path: Path) -> bool:
    """Test doubles may name a dead host deliberately."""
    if any(
        part.lower().endswith(("tests", ".tests", "testing")) for part in path.parts
    ):
        return True
    name = path.name.lower()
    return name.startswith("test_") or name.endswith(
        ("tests.cs", "test.cs", "_test.py", ".spec.ts", ".test.ts")
    )


def _host_pattern(host: str) -> re.Pattern[str]:
    """Match the host as a whole label, so a longer live host is not caught."""
    return re.compile(
        rf"(?<![A-Za-z0-9.-]){re.escape(host)}(?![A-Za-z0-9-])", re.IGNORECASE
    )


_PATTERNS = {
    host: _host_pattern(host) for host in list(UNREACHABLE_HOSTS) + list(SERVES_NO_API)
}


def flagged_hosts(text: str) -> list[str]:
    """Hosts from the registry that appear in ``text``."""
    return sorted(host for host, rx in _PATTERNS.items() if rx.search(text))


def _candidate_files(root: Path) -> list[Path]:
    """Tracked files only - rglob over this repo takes minutes and sees build output."""
    try:
        listing = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            check=True,
            timeout=120,
        ).stdout.decode("utf-8", "ignore")
        return [root / name for name in listing.split("\0") if name]
    except (OSError, subprocess.SubprocessError):
        return [p for p in root.rglob("*") if p.is_file()]


def collect_findings(root: Path) -> list[str]:
    """Return sorted ``relative/path::host`` for every unreachable endpoint."""
    findings: set[str] = set()
    for path in _candidate_files(root):
        if path.suffix.lower() not in SCANNED_SUFFIXES:
            continue
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        if _is_test_fixture(path) or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "standardbank" not in text.lower():
            continue

        relative = path.relative_to(root).as_posix()
        for host in flagged_hosts(text):
            findings.add(f"{relative}::{host}")
    return sorted(findings)


def load_baseline() -> set[str]:
    if not BASELINE_PATH.exists():
        return set()
    return {
        line.strip()
        for line in BASELINE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


@pytest.fixture(scope="module")
def repository_findings() -> frozenset[str]:
    return frozenset(collect_findings(REPO_ROOT))


def test_no_new_unreachable_bank_endpoints(repository_findings) -> None:
    added = sorted(repository_findings - load_baseline())
    detail = "\n  ".join(
        f"{entry}\n      {UNREACHABLE_HOSTS.get(host) or SERVES_NO_API.get(host, '')}"
        for entry in added
        for host in [entry.rsplit("::", 1)[1]]
    )
    assert not added, (
        "These reference a bank endpoint that does not answer:\n  "
        + detail
        + "\n\nUse the endpoint the bank supplied in writing. A hostname that "
        "merely resolves is not confirmation - see "
        "docs/bank-onboarding/CONNECTIVITY_AND_ENDPOINT_CONFIRMATION_REQUEST.md"
    )


def test_baseline_has_no_stale_entries(repository_findings) -> None:
    stale = sorted(load_baseline() - repository_findings)
    assert not stale, (
        "These baseline entries no longer exist. Delete them so the ratchet "
        "cannot loosen:\n  " + "\n  ".join(stale)
    )


def test_live_hosts_are_not_flagged() -> None:
    # The FNB gateway is live on /apigateway even though its root is not. An
    # earlier probe of the root alone produced the opposite, wrong conclusion.
    assert flagged_hosts("https://api.fnb.co.za/apigateway/oauth2/token/v2") == []
    assert flagged_hosts("https://api.p.fnb.co.za/apigateway") == []
    assert flagged_hosts("https://www.standardbank.co.za") == []
    assert flagged_hosts("https://businessonline.standardbank.co.za") == []


def test_dead_hosts_are_flagged() -> None:
    assert flagged_hosts("https://api.standardbank.co.za/open-banking/v3.1") == [
        "api.standardbank.co.za"
    ]
    assert flagged_hosts("https://identity.standardbank.co.za/oauth2/token") == [
        "identity.standardbank.co.za"
    ]
    # Resolves, serves nothing - still refused.
    assert flagged_hosts("https://api.standardbank.com/apigateway") == [
        "api.standardbank.com"
    ]


if __name__ == "__main__":
    if "--update-baseline" in sys.argv:
        found = collect_findings(REPO_ROOT)
        BASELINE_PATH.write_text(
            "# Bank endpoints that do not answer, present when this guard was "
            "introduced.\n"
            "# Ratchet only: entries may be deleted after a fix, never added.\n"
            "# Regenerate with:\n"
            "#   python tests/test_no_unreachable_bank_endpoints.py --update-baseline\n"
            + "\n".join(found)
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote {len(found)} entries to {BASELINE_PATH}")
    else:
        for entry in collect_findings(REPO_ROOT):
            print(entry)

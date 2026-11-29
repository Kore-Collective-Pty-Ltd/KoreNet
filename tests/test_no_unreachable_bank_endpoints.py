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

Documentation that records a host as dead (an evidence table, a repair note)
is not a usage, but must say so on the same line with the
``bank-endpoint-guard: documentation-only`` marker. The marker is honoured only
on a line that also states the dead status (NXDOMAIN / unreachable / 404) and
names the host bare - never as a URL (``https://host``, ``host/path``,
``host:443``) and never as the value of a key or assignment (``url: host``,
``"baseUrl": "host"``, ``BASE = "host"``). Anything else is still flagged.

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
    # Bank-connector defaults wired into korenet_infrastructure/banking_rails
    # (shipped in the globalpipelines image). Verified 2026-10: api.tymebank
    # and auth.wellsfargo.com are NXDOMAIN; api.capitecbank.co.za and
    # api.bankzero.co.za resolve as names but return no address (NODATA).
    "api.tymebank.co.za": "NXDOMAIN (verified 2026-10), TymeBank connector default",
    "auth.wellsfargo.com": "NXDOMAIN (verified 2026-10), Wells Fargo OAuth default",
    "api.capitecbank.co.za": "NODATA no-address (verified 2026-10), Capitec connector default",
    "api.bankzero.co.za": "NODATA no-address (verified 2026-10), Bank Zero connector default",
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


DOCUMENTATION_MARKER = "bank-endpoint-guard: documentation-only"

_DEAD_STATUS = re.compile(r"(?i)\b(?:NXDOMAIN|unreachable|404)\b")
# The host used as a URL: scheme or protocol-relative before it, a path or port
# after it.
_URL_BEFORE = re.compile(r"//$")
_URL_AFTER = re.compile(r"^(?:/|:\d)")
# The host as the value of a key or assignment (YAML, JSON, Python, C#, env).
_ASSIGNED_BEFORE = re.compile(r"[:=]\s*[\"'`]?$")


def _is_documentation_only(line: str, hosts: list[str]) -> bool:
    """A marked line that records a dead host without making it usable."""
    if DOCUMENTATION_MARKER not in line or not _DEAD_STATUS.search(line):
        return False
    for host in hosts:
        for match in _PATTERNS[host].finditer(line):
            before = line[: match.start()]
            after = line[match.end() :]
            if (
                _URL_BEFORE.search(before)
                or _URL_AFTER.search(after)
                or _ASSIGNED_BEFORE.search(before)
            ):
                return False
    return True


def flagged_hosts(text: str) -> list[str]:
    """Hosts from the registry that appear in ``text`` as a usable reference."""
    found: set[str] = set()
    for line in text.splitlines():
        hosts = [host for host, rx in _PATTERNS.items() if rx.search(line)]
        if hosts and not _is_documentation_only(line, hosts):
            found.update(hosts)
    return sorted(found)


_GENERIC_LABELS = {
    "api", "identity", "auth", "p", "www", "open", "openbanking",
    "apigateway", "co", "com", "net", "org", "za",
}


def _host_hint(host: str) -> str:
    """Distinctive label of a guarded host (api.p.standardbank.co.za -> standardbank)."""
    for label in host.split("."):
        if label.lower() not in _GENERIC_LABELS:
            return label.lower()
    return host.lower()


# Cheap pre-filter for collect_findings: a file can only contain a guarded
# host if it mentions one of these bank-name hints. Derived from the registry
# so new hosts extend the filter automatically.
_SCAN_HINTS = {
    _host_hint(host)
    for host in list(UNREACHABLE_HOSTS) + list(SERVES_NO_API)
}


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
        lowered = text.lower()
        if not any(hint in lowered for hint in _SCAN_HINTS):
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


_MARK = "# " + DOCUMENTATION_MARKER


def test_marked_dead_host_documentation_is_not_flagged() -> None:
    assert (
        flagged_hosts(
            f'    ["api.standardbank.co.za", "NXDOMAIN - record does not exist"],  {_MARK}'
        )
        == []
    )
    assert (
        flagged_hosts(f'    ["identity.standardbank.co.za", "Unreachable"],  {_MARK}')
        == []
    )
    assert (
        flagged_hosts(
            f'    ["api.standardbank.com", "TLS up; 404 on all tested paths"],  {_MARK}'
        )
        == []
    )
    assert (
        flagged_hosts(
            '      note: "repointed off NXDOMAIN api.standardbank.co.za to '
            f'openbanking.standardbank.co.za"  {_MARK}'
        )
        == []
    )


def test_unmarked_dead_host_documentation_is_still_flagged() -> None:
    assert flagged_hosts(
        '["api.standardbank.co.za", "NXDOMAIN - record does not exist"],'
    ) == ["api.standardbank.co.za"]


def test_marker_does_not_exempt_real_usage() -> None:
    usages = [
        # As a URL, even with the dead status stated.
        f'BASE = "https://api.standardbank.co.za/open-banking/v3.1"  # NXDOMAIN {_MARK}',
        f"token: //identity.standardbank.co.za/oauth2  # unreachable {_MARK}",
        f"api.standardbank.com/apigateway returns 404  {_MARK}",
        f"api.standardbank.co.za:443 NXDOMAIN  {_MARK}",
        # As a configured value, even bare.
        f"baseUrl: api.standardbank.co.za  # NXDOMAIN {_MARK}",
        f'"baseUrl": "api.standardbank.co.za",  // NXDOMAIN {_MARK}',
        f'HOST = "identity.standardbank.co.za"  # unreachable {_MARK}',
        f"STANDARD_BANK_HOST=api.standardbank.com  # 404 {_MARK}",
    ]
    for line in usages:
        assert flagged_hosts(line), line


def test_marker_needs_dead_status_and_same_line() -> None:
    assert flagged_hosts(
        f'["api.standardbank.co.za", "primary gateway"],  {_MARK}'
    ) == ["api.standardbank.co.za"]
    two_lines = f"{_MARK} NXDOMAIN\n" '["api.standardbank.co.za", "NXDOMAIN"],'
    assert flagged_hosts(two_lines) == ["api.standardbank.co.za"]


def test_one_unmarked_line_flags_the_file() -> None:
    text = (
        f'["api.standardbank.co.za", "NXDOMAIN"],  {_MARK}\n'
        'BASE = "https://api.standardbank.co.za/open-banking/v3.1"'
    )
    assert flagged_hosts(text) == ["api.standardbank.co.za"]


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

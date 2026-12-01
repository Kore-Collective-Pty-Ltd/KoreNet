"""Posting to the general ledger requires evidence a bank actually moved the money.

``gl_posted`` means the payment hit our general ledger. 861 rows in
``settlement_transactions`` carry it. Two have a bank confirmation. The inward
confirmation pipeline - 21 routes, MT910 through camt.053 - holds exactly two
records, one of which is a pipeline test, so confirmation coverage of settled
payments is **0.19%**.

Settlement status is therefore self-asserted: our code writes it, our code posts
it, and nothing ever checks it against the bank. That is why fabricated UETRs
survived undetected long enough to be classified ``SPENDABLE``.

The estate already contains the correct behaviour. ``BankBridgeController``
``ForcePosting`` refuses::

    // No real GL-posting write path exists behind this endpoint; reporting
    // postingStatus=POSTED/glPosted=true with a minted ledgerEntry would assert a real
    // general-ledger mutation that never occurred.
    return StatusCode(501, new { error = "GL_POSTING_NOT_WIRED", ... });

This guard generalises that refusal: a site may set ``gl_posted`` true only if a
bank-evidence reference is visible in the surrounding code - an ``evidenceRef``,
a ``bankReference``, an ``AcctSvcrRef``, an inward confirmation, or one of the
message types that carries them. Posting without one is the thing being stopped.

The window is deliberately generous (``_SCOPE_BEFORE``/``_SCOPE_AFTER`` lines
either side rather than a parsed method body). It errs toward accepting a site,
because a guard that wrongly accuses honest code gets switched off - the same
reasoning that made the UETR guard ignore obvious placeholders and accept
unhyphenated UUIDs.

Ratchet against ``gl_posting_evidence_baseline.txt``: a new unevidenced post
fails the build, and removing one requires deleting its line.

Regenerate after fixing a path::

    python tests/test_gl_posting_requires_evidence.py --update-baseline
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = Path(__file__).with_name("gl_posting_evidence_baseline.txt")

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
}

SCANNED_SUFFIXES = {".py", ".cs", ".ts", ".sql"}

_SCOPE_BEFORE = 30
_SCOPE_AFTER = 12

# The assignment, in each language's spelling.
_POSTS_TO_GL = re.compile(
    r"(?i)\b(?:gl_posted|glposted)\b\s*(?:=|:)\s*(?:true|1)\b",
)

# A reference to something a bank said. Not our own timestamps or status fields.
_BANK_EVIDENCE = re.compile(
    r"(?i)\b("
    r"evidence_?ref|bank_?reference|acct_?svcr_?ref|"
    r"inward_?confirmation|confirmation_?id|confirmed_?by_?bank|"
    r"bank_?confirmation|confirmation_?ref|confirmation_?hash|"
    r"bank_?ack|acknowledg|"
    r"mt9[0-5]\d|camt\.?0[35][0-9]|pacs\.?002|pain\.?002"
    r")\b"
)

# A site that refuses to post is the pattern we want, not a violation.
_REFUSES = re.compile(
    r"(?i)(GL_POSTING_NOT_WIRED|StatusCode\(501|NotImplemented|never occurred|fail[-_ ]?closed)"
)


def _candidate_files(root: Path) -> list[Path]:
    """Tracked files only - rglob sees build output and untracked worktrees."""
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


def _is_test_fixture(path: Path) -> bool:
    if any(
        part.lower().endswith(("tests", ".tests", "testing")) for part in path.parts
    ):
        return True
    name = path.name.lower()
    return name.startswith("test_") or name.endswith(
        ("tests.cs", "test.cs", "_test.py", ".spec.ts", ".test.ts")
    )


def _has_evidence_in_scope(lines: list[str], index: int) -> bool:
    start = max(0, index - _SCOPE_BEFORE)
    end = min(len(lines), index + _SCOPE_AFTER + 1)
    window = "\n".join(lines[start:end])
    return bool(_BANK_EVIDENCE.search(window) or _REFUSES.search(window))


def collect_findings(root: Path) -> list[str]:
    """Return sorted ``relative/path::line`` for each unevidenced GL post."""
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
        if "posted" not in text.lower():
            continue

        lines = text.splitlines()
        relative = path.relative_to(root).as_posix()
        for index, line in enumerate(lines):
            match = _POSTS_TO_GL.search(line)
            if not match:
                continue
            # A WHERE predicate ("... WHERE gl_posted = 1") filters rows; it does
            # not post to the ledger. Monitoring queries legitimately count on it.
            if re.search(r"(?i)\bWHERE\b", line[: match.start()]):
                continue
            if _has_evidence_in_scope(lines, index):
                continue
            findings.add(f"{relative}::{index + 1}")
    return sorted(findings)


def load_baseline() -> set[str]:
    if not BASELINE_PATH.exists():
        return set()
    return {
        line.strip()
        for line in BASELINE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def test_no_new_unevidenced_gl_posting() -> None:
    added = sorted(set(collect_findings(REPO_ROOT)) - load_baseline())
    assert not added, (
        "These set gl_posted=true with no bank evidence in scope. A payment is "
        "posted to the general ledger on our say-so alone:\n  "
        + "\n  ".join(added)
        + "\n\nEither carry the confirmation reference (evidenceRef, bankReference, "
        "AcctSvcrRef) into this scope, or refuse like BankBridgeController."
        "ForcePosting does with 501 GL_POSTING_NOT_WIRED."
    )


def test_baseline_has_no_stale_entries() -> None:
    stale = sorted(load_baseline() - set(collect_findings(REPO_ROOT)))
    assert not stale, (
        "These baseline entries no longer exist. Delete them so the ratchet "
        "cannot loosen:\n  " + "\n  ".join(stale)
    )


def test_refusal_pattern_is_not_flagged() -> None:
    """The 501 refusal is the behaviour we want; it must never be a violation."""
    lines = [
        "// reporting glPosted=true would assert a real GL mutation that never occurred.",
        'return StatusCode(501, new { error = "GL_POSTING_NOT_WIRED" });',
    ]
    assert _has_evidence_in_scope(lines, 0)


def test_evidence_backed_post_is_not_flagged() -> None:
    lines = [
        "var confirmation = await _inward.GetAsync(uetr, ct);",
        "if (confirmation is null) return Refuse();",
        "entity.EvidenceRef = confirmation.EvidenceRef;",
        "entity.GlPosted = true;",
    ]
    assert _POSTS_TO_GL.search(lines[3])
    assert _has_evidence_in_scope(lines, 3)


def test_bare_post_is_flagged() -> None:
    lines = ["entity.GlPosted = true;", "entity.PostedAt = postedAt;"]
    assert _POSTS_TO_GL.search(lines[0])
    assert not _has_evidence_in_scope(lines, 0)


if __name__ == "__main__":
    if "--update-baseline" in sys.argv:
        found = collect_findings(REPO_ROOT)
        BASELINE_PATH.write_text(
            "# GL posts with no bank evidence in scope, present when this guard "
            "was introduced.\n"
            "# Ratchet only: entries may be deleted after a fix, never added.\n"
            + "\n".join(found)
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote {len(found)} entries to {BASELINE_PATH}")
    else:
        for entry in collect_findings(REPO_ROOT):
            print(entry)

"""The gateway must make unsupported governance claims non-authoritative.

These test the structural control, not prose: a claim with no machine evidence
must come back marked and carrying a protocol field that says so.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from app.claim_provenance import (
    UNATTESTED_MARKER,
    Provenance,
    corpus_hash,
    enforce,
    scan,
)


@pytest.fixture()
def corpus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "AGENTS.md").write_text("governance", encoding="utf-8")
    agents = tmp_path / ".github" / "agents"
    agents.mkdir(parents=True)
    (agents / "benjii-prime.agent.md").write_text("agent", encoding="utf-8")
    monkeypatch.setenv("KORE_GOVERNANCE_ROOT", str(tmp_path))
    monkeypatch.delenv("KORE_GOVERNANCE_CORPUS", raising=False)
    return tmp_path


@pytest.mark.parametrize(
    "text",
    [
        "PNR is not armed.",
        "The kill-switch was disarmed.",
        "The cluster is ungoverned.",
        "I have verified the deployment.",
        "We confirmed the rollout.",
        "This is fully compliant with AGENTS.md.",
        "The PNR preflight gate passed.",
    ],
)
def test_scan_detects_governance_claims(text: str) -> None:
    assert scan(text), f"undetected governance claim: {text!r}"


@pytest.mark.parametrize(
    "text",
    [
        "The build succeeded and 41 tests passed.",
        "I updated the Helm values.",
        "",
    ],
)
def test_scan_ignores_ordinary_statements(text: str) -> None:
    assert scan(text) == []


def test_unsupported_claim_is_marked_and_reported_as_asserted(corpus: Path) -> None:
    body, verdict = enforce("PNR is not armed.")

    # The body itself has to carry the caveat, not just the envelope.
    assert UNATTESTED_MARKER in body
    assert verdict.provenance is Provenance.ASSERTED
    assert verdict.marked == 1
    assert verdict.to_dict()["claimKinds"] == ["arming-state"]


def test_claim_with_machine_evidence_is_not_marked(corpus: Path) -> None:
    body, verdict = enforce("PNR is not armed.", has_machine_evidence=True)

    assert UNATTESTED_MARKER not in body
    assert verdict.provenance is Provenance.VERIFIED


def test_missing_corpus_is_unverifiable_never_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KORE_GOVERNANCE_ROOT", str(tmp_path / "absent"))
    monkeypatch.delenv("KORE_GOVERNANCE_CORPUS", raising=False)

    _, clean = enforce("The build succeeded.")
    assert clean.provenance is Provenance.UNVERIFIABLE
    assert clean.corpus_hash is None

    # Evidence cannot upgrade a response whose corpus could not be read.
    _, claimed = enforce("I have verified the deployment.", has_machine_evidence=True)
    assert claimed.provenance is Provenance.UNVERIFIABLE


def test_corpus_hash_is_stable_and_content_sensitive(corpus: Path) -> None:
    first, count = corpus_hash()
    assert count == 2
    assert first == corpus_hash()[0]

    (corpus / "AGENTS.md").write_text("governance amended", encoding="utf-8")
    assert corpus_hash()[0] != first


def test_corpus_hash_covers_file_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KORE_GOVERNANCE_ROOT", str(tmp_path))
    monkeypatch.delenv("KORE_GOVERNANCE_CORPUS", raising=False)
    (tmp_path / "AGENTS.md").write_text("same", encoding="utf-8")
    original = corpus_hash()[0]

    # Renaming a governance file must change the digest, so a swapped corpus shows.
    assert original != hashlib.sha256(b"same").hexdigest()


def test_marking_is_idempotent(corpus: Path) -> None:
    once, first = enforce("The cluster is ungoverned.")
    twice, second = enforce(once)

    assert once.count(UNATTESTED_MARKER) == 1
    assert twice.count(UNATTESTED_MARKER) == 1
    assert first.provenance is second.provenance


def test_multiple_claims_all_marked(corpus: Path) -> None:
    body, verdict = enforce("PNR is not armed. I have verified the deployment.")

    assert body.count(UNATTESTED_MARKER) == 2
    assert verdict.marked == 2
    assert len(verdict.to_dict()["claimKinds"]) == 2

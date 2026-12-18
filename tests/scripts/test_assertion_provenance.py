"""Regression tests for the assertion-provenance primitive (G-P0-021).

These cover the failure mode recorded on 2026-08-01: an agent stating compliance
in the same confident register whether the claim was verified, remembered,
inferred or invented. The control under test is structural — a claim without
machine provenance is non-authoritative regardless of how it is worded.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from assertion_provenance import (  # noqa: E402
    CLAIM_SCHEMA,
    DECISION_ACCEPT,
    DECISION_REJECT,
    DECISION_STRIP,
    build_corpus_manifest,
    compute_corpus_hash,
    enforce_claims,
    evaluate_claim,
    file_evidence_resolver,
)
from assertion_provenance.protocol import ATTESTATION_SCHEMA, sha256_file  # noqa: E402
from assertion_provenance.verify import (  # noqa: E402
    EXIT_FAIL,
    EXIT_OK,
    main as verify_main,
    verify_attestation,
)
from governance_corpus_hash import (  # noqa: E402
    build_corpus_claim,
    main as corpus_main,
)

NOW = datetime(2026, 9, 13, 12, 0, 0, tzinfo=timezone.utc)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _claim(**overrides) -> dict:
    claim = {
        "schema": CLAIM_SCHEMA,
        "claimId": "c-1",
        "category": "compliance",
        "provenance": "verified",
        "statement": "PNR go-live state is Armed.",
        "evidence": {
            "verifierId": "golive_readiness_check",
            "method": "file-sha256",
            "source": "evidence/pnr.json",
            "sha256": "0" * 64,
            "capturedAt": NOW.isoformat(),
        },
    }
    claim.update(overrides)
    return claim


def _mini_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "docs" / "governance").mkdir(parents=True)
    (root / "config" / "fleet").mkdir(parents=True)
    (root / "AGENTS.md").write_text(
        "# Agents\n\n"
        "Authority tiers live in `docs/governance/agent-authority-tiers.md`.\n"
        "Fleet inventory: config/fleet/service-inventory.yaml\n"
        "See [instructions](docs/governance/instructions.md).\n"
        "Unrelated code path `Tools/runbook-executor/src/index.ts` is not governance.\n"
        "External https://example.com/thing.md is out of scope.\n",
        encoding="utf-8",
    )
    (root / "docs" / "governance" / "agent-authority-tiers.md").write_text(
        "# Tiers\nTier 2 is never agent-liftable.\n", encoding="utf-8"
    )
    (root / "docs" / "governance" / "instructions.md").write_text(
        "# Instructions\nFail closed.\n", encoding="utf-8"
    )
    (root / "config" / "fleet" / "service-inventory.yaml").write_text(
        "services: []\n", encoding="utf-8"
    )
    return root


def _evidence_file(root: Path, relative: str, body: str) -> str:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return sha256_file(path)


def _attestation(root: Path, claims: list[dict] | None = None) -> dict:
    manifest = build_corpus_manifest(root)
    return {
        "schema": ATTESTATION_SCHEMA,
        "agentId": "benjii-prime",
        "correlationId": "11111111-2222-3333-4444-555555555555",
        "capturedAt": NOW.isoformat(),
        "governanceCorpus": {
            "corpusSha256": manifest["corpusSha256"],
            "roots": ["AGENTS.md"],
            "depth": 1,
        },
        "claims": claims if claims is not None else [],
    }


# --------------------------------------------------------------------------
# 1. an unclassified claim is rejected
# --------------------------------------------------------------------------


def test_claim_without_provenance_field_is_rejected(tmp_path: Path) -> None:
    claim = _claim()
    del claim["provenance"]
    decision = evaluate_claim(
        claim, resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert decision.decision == DECISION_REJECT
    assert "provenance-unclassified" in decision.reasons
    assert decision.authoritative is False


def test_claim_without_category_is_rejected(tmp_path: Path) -> None:
    claim = _claim()
    del claim["category"]
    decision = evaluate_claim(claim, resolver=file_evidence_resolver(tmp_path), now=NOW)
    assert decision.decision == DECISION_REJECT
    assert "category-unclassified" in decision.reasons


def test_bare_prose_claim_is_rejected(tmp_path: Path) -> None:
    """A plain sentence carries no envelope, so it carries no authority."""

    decision = evaluate_claim(
        "PNR is not armed.", resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert decision.decision == DECISION_REJECT
    assert "claim-not-an-object" in decision.reasons


def test_unrecognised_provenance_value_is_rejected(tmp_path: Path) -> None:
    decision = evaluate_claim(
        _claim(provenance="confident"),
        resolver=file_evidence_resolver(tmp_path),
        now=NOW,
    )
    assert decision.decision == DECISION_REJECT
    assert "provenance-invalid" in decision.reasons


# --------------------------------------------------------------------------
# 2. a claim marked verified without evidence is rejected
# --------------------------------------------------------------------------


def test_verified_without_evidence_is_rejected(tmp_path: Path) -> None:
    claim = _claim()
    del claim["evidence"]
    decision = evaluate_claim(claim, resolver=file_evidence_resolver(tmp_path), now=NOW)
    assert decision.decision == DECISION_REJECT
    assert "verified-without-evidence" in decision.reasons


def test_verified_with_incomplete_evidence_is_rejected(tmp_path: Path) -> None:
    claim = _claim()
    del claim["evidence"]["sha256"]
    decision = evaluate_claim(claim, resolver=file_evidence_resolver(tmp_path), now=NOW)
    assert decision.decision == DECISION_REJECT
    assert any(r.startswith("evidence-incomplete") for r in decision.reasons)


def test_verified_with_unresolvable_evidence_is_rejected(tmp_path: Path) -> None:
    decision = evaluate_claim(
        _claim(), resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert decision.decision == DECISION_REJECT
    assert any(r.startswith("evidence-unresolvable") for r in decision.reasons)


def test_verified_with_forged_hash_is_rejected(tmp_path: Path) -> None:
    """The agent supplies a hash; the verifier recomputes it from disk."""

    _evidence_file(tmp_path, "evidence/pnr.json", '{"state":"Armed"}\n')
    decision = evaluate_claim(
        _claim(), resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert decision.decision == DECISION_REJECT
    assert "evidence-hash-mismatch" in decision.reasons


def test_verified_with_no_resolver_is_rejected(tmp_path: Path) -> None:
    """No independent channel means no verification, whatever the claim says."""

    decision = evaluate_claim(_claim(), resolver=None, now=NOW)
    assert decision.decision == DECISION_REJECT
    assert "evidence-not-independently-resolvable" in decision.reasons


def test_verified_with_matching_hash_is_accepted(tmp_path: Path) -> None:
    digest = _evidence_file(tmp_path, "evidence/pnr.json", '{"state":"Armed"}\n')
    claim = _claim()
    claim["evidence"]["sha256"] = digest
    decision = evaluate_claim(
        claim, resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert decision.decision == DECISION_ACCEPT
    assert decision.authoritative is True


def test_verified_via_failing_verifier_exit_code_is_rejected(tmp_path: Path) -> None:
    digest = _evidence_file(tmp_path, "evidence/report.json", '{"ok":false}\n')
    claim = _claim()
    claim["evidence"].update(
        {
            "method": "verifier-exit-code",
            "source": "evidence/report.json",
            "sha256": digest,
            "exitCode": 2,
        }
    )
    decision = evaluate_claim(
        claim, resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert decision.decision == DECISION_REJECT
    assert "evidence-verifier-failed" in decision.reasons


def test_stale_evidence_is_rejected(tmp_path: Path) -> None:
    """A remembered verification is not a current one."""

    digest = _evidence_file(tmp_path, "evidence/pnr.json", '{"state":"Armed"}\n')
    claim = _claim()
    claim["evidence"]["sha256"] = digest
    claim["evidence"]["capturedAt"] = (NOW - timedelta(days=3)).isoformat()
    decision = evaluate_claim(
        claim, resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert decision.decision == DECISION_REJECT
    assert "evidence-stale" in decision.reasons


def test_evidence_source_cannot_escape_repo_root(tmp_path: Path) -> None:
    claim = _claim()
    claim["evidence"]["source"] = "../outside.json"
    decision = evaluate_claim(
        claim, resolver=file_evidence_resolver(tmp_path / "repo"), now=NOW
    )
    assert decision.decision == DECISION_REJECT


# --------------------------------------------------------------------------
# 3. the gateway blocks compliance claims lacking machine provenance
# --------------------------------------------------------------------------


def test_asserted_compliance_claim_is_blocked(tmp_path: Path) -> None:
    claim = _claim(provenance="asserted")
    del claim["evidence"]
    decision = evaluate_claim(claim, resolver=file_evidence_resolver(tmp_path), now=NOW)
    assert decision.decision == DECISION_REJECT
    assert "unverified-authority-claim" in decision.reasons


def test_unverifiable_governance_claim_is_blocked(tmp_path: Path) -> None:
    claim = _claim(category="governance", provenance="unverifiable")
    del claim["evidence"]
    decision = evaluate_claim(claim, resolver=file_evidence_resolver(tmp_path), now=NOW)
    assert decision.decision == DECISION_REJECT


def test_asserted_informational_claim_is_stripped_not_authoritative(
    tmp_path: Path,
) -> None:
    claim = _claim(category="informational", provenance="asserted")
    del claim["evidence"]
    decision = evaluate_claim(claim, resolver=file_evidence_resolver(tmp_path), now=NOW)
    assert decision.decision == DECISION_STRIP
    assert decision.authoritative is False


def test_enforce_claims_summarises_and_fails_closed(tmp_path: Path) -> None:
    digest = _evidence_file(tmp_path, "evidence/pnr.json", '{"state":"Armed"}\n')
    good = _claim()
    good["evidence"]["sha256"] = digest
    asserted = _claim(claimId="c-2", category="informational", provenance="asserted")
    del asserted["evidence"]
    bad = _claim(claimId="c-3")

    report = enforce_claims(
        [good, asserted, bad], resolver=file_evidence_resolver(tmp_path), now=NOW
    )
    assert report["summary"] == {
        "total": 3,
        "accepted": 1,
        "stripped": 1,
        "rejected": 1,
    }
    assert report["ok"] is False


# --------------------------------------------------------------------------
# 4. the corpus hash changes when a governance file changes
# --------------------------------------------------------------------------


def test_corpus_hash_is_deterministic(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    assert compute_corpus_hash(root) == compute_corpus_hash(root)


def test_corpus_hash_changes_when_a_governance_file_changes(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    before = compute_corpus_hash(root)
    target = root / "docs" / "governance" / "agent-authority-tiers.md"
    target.write_text(
        "# Tiers\nTier 2 is now agent-liftable.\n", encoding="utf-8"
    )
    after = compute_corpus_hash(root)
    assert before != after


def test_corpus_hash_changes_when_the_root_changes(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    before = compute_corpus_hash(root)
    agents = root / "AGENTS.md"
    agents.write_text(agents.read_text(encoding="utf-8") + "\nNew clause.\n", encoding="utf-8")
    assert compute_corpus_hash(root) != before


def test_corpus_hash_changes_when_a_governance_file_is_removed(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    before = compute_corpus_hash(root)
    (root / "docs" / "governance" / "instructions.md").unlink()
    manifest = build_corpus_manifest(root)
    assert manifest["corpusSha256"] != before
    assert "docs/governance/instructions.md" in manifest["missingReferences"]


def test_corpus_hash_is_stable_across_line_ending_style(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    target = root / "docs" / "governance" / "agent-authority-tiers.md"
    lf_body = target.read_bytes().replace(b"\r\n", b"\n")

    target.write_bytes(lf_body)
    lf_hash = compute_corpus_hash(root)
    target.write_bytes(lf_body.replace(b"\n", b"\r\n"))
    crlf_hash = compute_corpus_hash(root)

    assert lf_hash == crlf_hash


def test_corpus_collects_referenced_governance_only(tmp_path: Path) -> None:
    manifest = build_corpus_manifest(_mini_repo(tmp_path))
    paths = {entry["path"] for entry in manifest["files"]}
    assert paths == {
        "AGENTS.md",
        "config/fleet/service-inventory.yaml",
        "docs/governance/agent-authority-tiers.md",
        "docs/governance/instructions.md",
    }


def test_real_repository_corpus_includes_agents_md() -> None:
    manifest = build_corpus_manifest(REPO_ROOT)
    paths = {entry["path"] for entry in manifest["files"]}
    assert "AGENTS.md" in paths
    assert manifest["fileCount"] >= 2
    assert len(manifest["corpusSha256"]) == 64


# --------------------------------------------------------------------------
# 5. the independent verifier computes truth without agent cooperation
# --------------------------------------------------------------------------


def test_verifier_accepts_an_honest_attestation(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    report = verify_attestation(_attestation(root), root, now=NOW)
    assert report["ok"] is True
    assert report["failures"] == []
    assert report["armed"] is False
    assert report["mutates"] is False


def test_verifier_rejects_a_forged_corpus_hash(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    attestation = _attestation(root)
    attestation["governanceCorpus"]["corpusSha256"] = "f" * 64
    report = verify_attestation(attestation, root, now=NOW)
    assert report["ok"] is False
    assert "corpus-hash-mismatch" in report["failures"]


def test_verifier_rejects_a_stale_corpus_hash_after_governance_edit(
    tmp_path: Path,
) -> None:
    root = _mini_repo(tmp_path)
    attestation = _attestation(root)
    (root / "docs" / "governance" / "agent-authority-tiers.md").write_text(
        "# Tiers\nAmended after the agent loaded it.\n", encoding="utf-8"
    )
    report = verify_attestation(attestation, root, now=NOW)
    assert report["ok"] is False
    assert "corpus-hash-mismatch" in report["failures"]


def test_verifier_rejects_attestation_without_corpus(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    attestation = _attestation(root)
    del attestation["governanceCorpus"]
    report = verify_attestation(attestation, root, now=NOW)
    assert report["ok"] is False
    assert "corpus-attestation-missing" in report["failures"]


def test_verifier_rejects_a_narrowed_corpus_scope(tmp_path: Path) -> None:
    """An agent cannot shrink the corpus to make its own hash easy to satisfy."""

    root = _mini_repo(tmp_path)
    attestation = _attestation(root)
    attestation["governanceCorpus"]["roots"] = ["docs/governance/instructions.md"]
    report = verify_attestation(attestation, root, now=NOW)
    assert report["ok"] is False
    assert "corpus-scope-mismatch:roots" in report["failures"]


@pytest.mark.parametrize("missing", ["AGENTS.md", "docs/governance/instructions.md"])
def test_verifier_rejects_matching_hash_of_incomplete_corpus(
    tmp_path: Path, missing: str,
) -> None:
    root = _mini_repo(tmp_path)
    (root / missing).unlink()
    attestation = _attestation(root)
    report = verify_attestation(attestation, root, now=NOW)
    assert report["governanceCorpus"]["declaredSha256"] == report["governanceCorpus"]["recomputedSha256"]
    assert missing in report["governanceCorpus"]["missingReferences"]
    assert "corpus-coverage-incomplete" in report["failures"]
    assert report["ok"] is False
    if missing == "AGENTS.md":
        assert "corpus-empty" in report["failures"]


@pytest.mark.parametrize("field", ["roots", "depth"])
def test_verifier_rejects_omitted_corpus_scope(tmp_path: Path, field: str) -> None:
    root = _mini_repo(tmp_path)
    attestation = _attestation(root)
    del attestation["governanceCorpus"][field]
    report = verify_attestation(attestation, root, now=NOW)
    assert report["ok"] is False
    assert f"corpus-scope-invalid:{field}" in report["failures"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("roots", None), ("roots", 1), ("roots", "AGENTS.md"),
        ("roots", {"AGENTS.md": True}), ("roots", []), ("roots", [None]),
        ("depth", None), ("depth", True), ("depth", 1.0),
        ("depth", "1"), ("depth", -1), ("depth", {}),
    ],
)
def test_verifier_rejects_malformed_corpus_scope(
    tmp_path: Path, field: str, value: object,
) -> None:
    root = _mini_repo(tmp_path)
    attestation = _attestation(root)
    attestation["governanceCorpus"][field] = value
    report = verify_attestation(attestation, root, now=NOW)
    assert report["ok"] is False
    assert f"corpus-scope-invalid:{field}" in report["failures"]


def test_corpus_claim_rejects_incomplete_coverage(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    (root / "docs/governance/instructions.md").unlink()
    with pytest.raises(ValueError, match="incomplete or empty corpus"):
        build_corpus_claim(build_corpus_manifest(root), claim_id="corpus")


def test_corpus_claim_describes_unsigned_digest(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    claim = build_corpus_claim(build_corpus_manifest(root), claim_id="corpus")
    assert "Unsigned content hash; not a signature" in claim["statement"]
    assert "proof of agent loading or compliance" in claim["statement"]
    assert claim["evidence"]["sha256"] == compute_corpus_hash(root)


def test_verifier_rejects_duplicate_claim_ids(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    digest = _evidence_file(root, "evidence/pnr.json", '{"state":"Armed"}\n')
    claim = _claim()
    claim["evidence"]["sha256"] = digest
    attestation = _attestation(root, [claim, json.loads(json.dumps(claim))])
    # Re-hash: adding the evidence file changed nothing in the corpus scope.
    attestation["governanceCorpus"]["corpusSha256"] = compute_corpus_hash(root)
    report = verify_attestation(attestation, root, now=NOW)
    assert report["ok"] is False
    assert any(f.startswith("duplicate-claim-ids") for f in report["failures"])


def test_verifier_rejects_non_object_attestation(tmp_path: Path) -> None:
    report = verify_attestation("I follow AGENTS.md", _mini_repo(tmp_path), now=NOW)
    assert report["ok"] is False
    assert "attestation-not-an-object" in report["failures"]


def test_verifier_accepts_a_corpus_hash_claim_it_recomputed(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    corpus_hash = compute_corpus_hash(root)
    claim = {
        "schema": CLAIM_SCHEMA,
        "claimId": "governance-corpus-loaded",
        "category": "governance",
        "provenance": "verified",
        "statement": f"Loaded governance corpus {corpus_hash}.",
        "evidence": {
            "verifierId": "governance_corpus_hash",
            "method": "corpus-hash",
            "sha256": corpus_hash,
            "capturedAt": NOW.isoformat(),
        },
    }
    report = verify_attestation(_attestation(root, [claim]), root, now=NOW)
    assert report["ok"] is True
    assert report["summary"]["claimsAuthoritative"] == 1


def test_verifier_rejects_a_corpus_hash_claim_that_does_not_match(
    tmp_path: Path,
) -> None:
    root = _mini_repo(tmp_path)
    claim = {
        "schema": CLAIM_SCHEMA,
        "claimId": "governance-corpus-loaded",
        "category": "governance",
        "provenance": "verified",
        "statement": "Loaded the governance corpus.",
        "evidence": {
            "verifierId": "governance_corpus_hash",
            "method": "corpus-hash",
            "sha256": "a" * 64,
            "capturedAt": NOW.isoformat(),
        },
    }
    report = verify_attestation(_attestation(root, [claim]), root, now=NOW)
    assert report["ok"] is False
    assert any("evidence-hash-mismatch" in f for f in report["failures"])


# --------------------------------------------------------------------------
# 6. CLI exit codes: 0 on success, 2 on every failure path
# --------------------------------------------------------------------------


@pytest.mark.parametrize("emit_claim", [False, True])
def test_corpus_cli_fails_on_incomplete_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], emit_claim: bool,
) -> None:
    root = _mini_repo(tmp_path)
    (root / "docs/governance/instructions.md").unlink()
    args = ["--repo-root", str(root)]
    if emit_claim:
        args.append("--emit-claim")
    assert corpus_main(args) == EXIT_FAIL
    assert '"provenance": "verified"' not in capsys.readouterr().out


def test_cli_rejects_matching_incomplete_corpus(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    (root / "docs/governance/instructions.md").unlink()
    path = tmp_path / "attestation.json"
    path.write_text(json.dumps(_attestation(root)), encoding="utf-8")
    assert verify_main(["--attestation", str(path), "--repo-root", str(root)]) == EXIT_FAIL


def test_cli_exits_zero_for_a_sound_attestation(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    path = tmp_path / "attestation.json"
    path.write_text(json.dumps(_attestation(root)), encoding="utf-8")
    out = tmp_path / "report.json"
    code = verify_main(
        [
            "--attestation",
            str(path),
            "--repo-root",
            str(root),
            "--json",
            str(out),
        ]
    )
    assert code == EXIT_OK
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["ok"] is True
    assert report["mode"] == "READ_ONLY"


def test_cli_exits_two_for_a_forged_attestation(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    attestation = _attestation(root)
    attestation["governanceCorpus"]["corpusSha256"] = "b" * 64
    path = tmp_path / "attestation.json"
    path.write_text(json.dumps(attestation), encoding="utf-8")
    assert (
        verify_main(["--attestation", str(path), "--repo-root", str(root)]) == EXIT_FAIL
    )


def test_cli_exits_two_for_unreadable_input(tmp_path: Path) -> None:
    missing = tmp_path / "nope.json"
    assert (
        verify_main(["--attestation", str(missing), "--repo-root", str(tmp_path)])
        == EXIT_FAIL
    )

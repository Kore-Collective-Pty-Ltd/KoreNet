"""Test signed independent handoff controls with disposable local keys."""

import hashlib
import importlib.util
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "Scripts/mqsga/verify_independent_handoff.py"
)
SPEC = importlib.util.spec_from_file_location("mqsga_handoff", SCRIPT)
handoff = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(handoff)
COMMIT = "a" * 40
DIGEST = "sha256:" + "b" * 64


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def sign(root, name, data, private):
    path = root / (name + ".json")
    write(path, data)
    subprocess.run(
        [
            "openssl",
            "dgst",
            "-sha256",
            "-sign",
            str(private),
            "-out",
            str(root / (name + ".sig")),
            str(path),
        ],
        check=True,
        capture_output=True,
    )


def keypair(root, name):
    private = root / (name + "-private.pem")
    public = root / (name + "-public.pem")
    subprocess.run(
        [
            "openssl",
            "genpkey",
            "-algorithm",
            "RSA",
            "-pkeyopt",
            "rsa_keygen_bits:2048",
            "-out",
            str(private),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["openssl", "pkey", "-in", str(private), "-pubout", "-out", str(public)],
        check=True,
        capture_output=True,
    )
    return private, public


@pytest.fixture
def bundle(tmp_path):
    assert shutil.which("openssl"), "OpenSSL is required for assurance regression tests"
    root = tmp_path / "package"
    root.mkdir()
    repo = tmp_path / "repo"
    base = repo / "config/supernodes"
    base.mkdir(parents=True)
    caps = ["OMEGA-" + str(i) for i in range(77)]
    nodes = ["SN-" + str(i) for i in range(33)]
    write(
        base / "omega-capability-certification.v1.json",
        {"capabilities": [{"catalogueId": x} for x in caps]},
    )
    write(base / "certification-matrix.v1.json", {"nodes": [{"id": x} for x in nodes]})
    release_private, release_public = keypair(tmp_path, "release")
    auditor_private, auditor_public = keypair(tmp_path, "auditor")
    now = datetime.now(timezone.utc)
    timestamp = {
        "issued_at": (now - timedelta(hours=2)).isoformat(),
        "expires_at": (now + timedelta(days=1)).isoformat(),
    }
    scope = {
        **timestamp,
        "schema": "korenet.mqsga-release-scope/v1",
        "authority_id": "release-authority",
        "release_id": "test-only",
        "commit": COMMIT,
        "subjects": [
            {
                "subject_id": x,
                "image_digest": DIGEST,
                "excluded_identities": ["owner", "builder", "signer"],
            }
            for x in caps + nodes
        ],
    }
    sign(root, "scope", scope, release_private)
    artifact = root / "test-evidence.txt"
    artifact.write_text(
        "synthetic fixture, never production evidence", encoding="utf-8"
    )
    evidence = {
        "file": artifact.name,
        "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        "source_ref": "https://example.invalid/test",
    }

    def review(phase):
        issued = now - timedelta(hours=1 if phase == "pre" else 0, minutes=5)
        return {
            **timestamp,
            "issued_at": issued.isoformat(),
            "schema": "korenet.mqsga-independent-review/v1",
            "phase": phase,
            "release_id": "test-only",
            "commit": COMMIT,
            "scope_sha256": handoff.digest_file(root / "scope.json"),
            "auditor_id": "independent-auditor",
            "auditor_key_sha256": handoff.fingerprint(auditor_public),
            "subjects": [
                {
                    "subject_id": x,
                    "image_digest": DIGEST,
                    "runtime_digest": DIGEST if phase == "post" else None,
                    "open_findings": [],
                    "gates": [
                        {
                            "gate": gate,
                            "verdict": (
                                "NOT_RUN"
                                if phase == "pre" and gate in handoff.POST_ONLY
                                else "PASS"
                            ),
                            "evidence": (
                                []
                                if phase == "pre" and gate in handoff.POST_ONLY
                                else [evidence]
                            ),
                            "findings": [],
                        }
                        for gate in sorted(handoff.GATES)
                    ],
                    "audit_record": {
                        "audit_id": phase + "-" + x,
                        "persistence": "mssql:omega_mqsga",
                        "seal_verified": True,
                        "outcome": (
                            "AuditIncomplete" if phase == "pre" else "ControlsVerified"
                        ),
                        "receipt": evidence,
                    },
                }
                for x in caps + nodes
            ],
        }

    pre = review("pre")
    sign(root, "pre", pre, auditor_private)
    post = review("post")
    post["pre_sha256"] = handoff.digest_file(root / "pre.json")
    sign(root, "post", post, auditor_private)
    return root, repo, release_public, auditor_public, auditor_private, post


def verify(bundle, phase="post"):
    root, repo, release_public, auditor_public, _, _ = bundle
    return handoff.verify(
        root,
        repo,
        COMMIT,
        phase,
        release_public,
        auditor_public,
        "release-authority",
        "independent-auditor",
    )


def test_both_phases_validate_without_certifying(bundle):
    assert verify(bundle, "pre")["subject_count"] == 110
    result = verify(bundle)
    assert result["status"] == "SIGNED_HANDOFF_VALIDATED_NOT_CERTIFIED"
    assert result["production_acceptance"] == "NOT_ASSERTED"


def test_tampered_signed_document_fails(bundle):
    root = bundle[0]
    with (root / "post.json").open("a") as stream:
        stream.write(" ")
    with pytest.raises(subprocess.CalledProcessError):
        verify(bundle)


def test_missing_subject_fails_even_when_signed(bundle):
    root, _, _, _, private, post = bundle
    post["subjects"].pop()
    sign(root, "post", post, private)
    with pytest.raises(ValueError, match="missing or extra subjects"):
        verify(bundle)


def test_wrong_runtime_digest_fails_even_when_signed(bundle):
    root, _, _, _, private, post = bundle
    post["subjects"][0]["runtime_digest"] = "sha256:" + "c" * 64
    sign(root, "post", post, private)
    with pytest.raises(ValueError, match="runtime digest mismatch"):
        verify(bundle)


def test_evidence_tampering_fails(bundle):
    (bundle[0] / "test-evidence.txt").write_text("changed")
    with pytest.raises(ValueError, match="evidence digest mismatch"):
        verify(bundle)


def test_same_key_refused(bundle):
    root, repo, release_public, _, _, _ = bundle
    with pytest.raises(ValueError, match="same signing key"):
        handoff.verify(
            root,
            repo,
            COMMIT,
            "pre",
            release_public,
            release_public,
            "release-authority",
            "independent-auditor",
        )

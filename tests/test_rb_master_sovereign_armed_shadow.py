"""G-P1-005 cover: the RB-MASTER-SOVEREIGN-ARMED-V1 shadow rehearsal harness
must emit a verifiable, LICK-signed SHADOW_RUN_EVIDENCE artifact — and the
signature scheme must be byte-identical to what
``PnrShadowAttestationValidator`` (KoreOps.PNR.Module) verifies.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
HARNESS = REPO_ROOT / "tests" / "run_rb_master_sovereign_armed_shadow.py"
RUNBOOK_ID = "RB-MASTER-SOVEREIGN-ARMED-V1"

# Fixed TEST-ONLY key — never a real credential.
TEST_KEY_B64 = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8="
TEST_KEY = __import__("base64").b64decode(TEST_KEY_B64)

LICK_FIELDS = ("lickTimestamp", "lickKeyId", "lickAlgorithm", "lickSignature")


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _verify_artifact(path: Path, key: bytes = TEST_KEY) -> list[str]:
    """Independent re-implementation of the validator's checks."""
    failures: list[str] = []
    doc = json.loads(path.read_text(encoding="utf-8"))

    if doc.get("schema") != "korenet.shadow_run_evidence/v1":
        failures.append("schema")
    if doc.get("runbookId") != RUNBOOK_ID:
        failures.append("runbookId")
    for flag, want in (("executeMode", False), ("armed", False),
                       ("armPerformed", False), ("failClosed", True),
                       ("writesSuppressed", True), ("movesMoney", False),
                       ("shadowMode", True)):
        if doc.get(flag) is not want:
            failures.append(flag)
    if doc.get("externalDispatches") != 0:
        failures.append("externalDispatches")
    if not doc.get("result", {}).get("allStepsPassed"):
        failures.append("allStepsPassed")
    for step in doc.get("steps", []):
        if step.get("status") not in ("PASS", "SHADOW"):
            failures.append(f"step:{step.get('id')}")

    body = {k: v for k, v in doc.items()
            if k != "evidenceHash" and k not in LICK_FIELDS}
    if _sha256(_canonical(body)) != doc.get("evidenceHash"):
        failures.append("evidenceHash")

    sig = doc.get("lickSignature")
    ts = doc.get("lickTimestamp")
    if not sig or not isinstance(ts, int):
        failures.append("unsigned")
    else:
        signed = {k: v for k, v in doc.items() if k not in LICK_FIELDS}
        expected = hmac.new(
            key, f"{_canonical(signed)}\n{ts}".encode("utf-8"),
            hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, str(sig).lower()):
            failures.append("lickSignature")
    return failures


def _run_harness(tmp_path: Path, *extra: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["KORE_LICK_HMAC_KEY"] = TEST_KEY_B64
    env["PNR_SHADOW_EVIDENCE_DIR"] = str(tmp_path)
    return subprocess.run(
        [sys.executable, str(HARNESS), "--emit-dir", str(tmp_path), *extra],
        capture_output=True, text=True, timeout=300, env=env, cwd=str(REPO_ROOT),
    )


def _latest_artifact(tmp_path: Path) -> Path:
    files = sorted(tmp_path.glob(f"SHADOW_RUN_EVIDENCE_{RUNBOOK_ID}_*.json"))
    assert files, "harness emitted no evidence artifact"
    return files[-1]


def test_harness_emits_verifiable_signed_evidence(tmp_path):
    proc = _run_harness(tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    artifact = _latest_artifact(tmp_path)
    assert _verify_artifact(artifact) == []

    doc = json.loads(artifact.read_text(encoding="utf-8"))
    assert doc["mode"] == "SHADOW_ONLY"
    assert doc["executeMode"] is False
    assert doc["armed"] is False
    assert doc["armPerformed"] is False
    assert doc["writesSuppressed"] is True
    assert doc["externalDispatches"] == 0
    assert doc["result"]["allStepsPassed"] is True
    m = doc["metrics"]
    assert m["teamsVisibilityPercent"] == 100
    assert m["crmAnchoringPercent"] == 100
    assert m["silentApprovals"] == 0
    assert m["unapprovedPayments"] == 0
    assert m["unverifiedReleases"] == 0
    # Markdown companion exists (audit convention).
    assert list(tmp_path.glob(f"SHADOW_RUN_EVIDENCE_{RUNBOOK_ID}_*.md"))


def test_tampered_evidence_fails_verification(tmp_path):
    proc = _run_harness(tmp_path)
    assert proc.returncode == 0, proc.stderr
    artifact = _latest_artifact(tmp_path)
    doc = json.loads(artifact.read_text(encoding="utf-8"))
    doc["metrics"]["unapprovedPayments"] = 7  # fabricate a passing->failing flip
    artifact.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    failures = _verify_artifact(artifact)
    assert "evidenceHash" in failures
    assert "lickSignature" in failures


def test_wrong_key_fails_verification(tmp_path):
    proc = _run_harness(tmp_path)
    assert proc.returncode == 0, proc.stderr
    artifact = _latest_artifact(tmp_path)
    wrong = b"0" * 32
    assert "lickSignature" in _verify_artifact(artifact, key=wrong)


def test_unsigned_mode_emits_rejected_artifact(tmp_path):
    env = dict(os.environ)
    env.pop("KORE_LICK_HMAC_KEY", None)
    env.pop("LICK_HMAC_KEY", None)
    env["PNR_SHADOW_EVIDENCE_DIR"] = str(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(HARNESS), "--emit-dir", str(tmp_path),
         "--allow-unsigned"],
        capture_output=True, text=True, timeout=300, env=env, cwd=str(REPO_ROOT),
    )
    # Unsigned still runs the rehearsal but the artifact cannot verify.
    assert proc.returncode == 0, proc.stderr
    artifact = _latest_artifact(tmp_path)
    doc = json.loads(artifact.read_text(encoding="utf-8"))
    assert doc.get("signature") == "UNSIGNED-DEV-ONLY"
    assert "lickSignature" not in doc
    assert "unsigned" in _verify_artifact(artifact)


def test_missing_signing_key_refuses_to_emit(tmp_path):
    env = dict(os.environ)
    env.pop("KORE_LICK_HMAC_KEY", None)
    env.pop("LICK_HMAC_KEY", None)
    env["PNR_SHADOW_EVIDENCE_DIR"] = str(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(HARNESS), "--emit-dir", str(tmp_path)],
        capture_output=True, text=True, timeout=300, env=env, cwd=str(REPO_ROOT),
    )
    assert proc.returncode != 0
    assert "LICK signing key" in (proc.stdout + proc.stderr)
    assert not list(tmp_path.glob("SHADOW_RUN_EVIDENCE_*.json"))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))

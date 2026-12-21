"""Tests for the shared sovereign evidence utility."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path

import pytest

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    canonical_json,
    canonical_sha256,
    evidence_dir,
    lick_sign,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    write_evidence_pack,
)


class TestResolveLickHmacKey:
    def test_empty_raises(self) -> None:
        with pytest.raises(SovereignEvidenceError, match="LICK_HMAC_KEY"):
            resolve_lick_hmac_key("")

    def test_none_raises(self) -> None:
        with pytest.raises(SovereignEvidenceError):
            resolve_lick_hmac_key(None)

    def test_whitespace_only_raises(self) -> None:
        with pytest.raises(SovereignEvidenceError):
            resolve_lick_hmac_key("   ")

    def test_0x_hex(self) -> None:
        assert resolve_lick_hmac_key("0xdeadbeef") == b"\xde\xad\xbe\xef"

    def test_raw_hex(self) -> None:
        assert resolve_lick_hmac_key("deadbeef") == b"\xde\xad\xbe\xef"

    def test_utf8_fallback(self) -> None:
        assert resolve_lick_hmac_key("hello world") == b"hello world"

    def test_invalid_0x_hex_raises(self) -> None:
        with pytest.raises(SovereignEvidenceError, match="not valid hex"):
            resolve_lick_hmac_key("0xZZ")


class TestLoadHmacKeyFromEnv:
    def test_reads_default_var(self) -> None:
        assert (
            load_hmac_key_from_env({"LICK_HMAC_KEY": "0x01020304"})
            == b"\x01\x02\x03\x04"
        )

    def test_missing_raises(self) -> None:
        with pytest.raises(SovereignEvidenceError):
            load_hmac_key_from_env({})


class TestCanonicalSerialization:
    def test_sort_keys(self) -> None:
        assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'

    def test_separator_compact(self) -> None:
        assert canonical_json({"a": [1, 2]}) == '{"a":[1,2]}'

    def test_sha_stable_across_insertion_order(self) -> None:
        a = canonical_sha256({"x": 1, "y": [1, 2, 3]})
        b = canonical_sha256({"y": [1, 2, 3], "x": 1})
        assert a == b


class TestLickSign:
    def test_deterministic(self) -> None:
        key = b"k" * 32
        payload = {"foo": 1}
        sha = canonical_sha256(payload)
        a = lick_sign(key, sha, payload)
        b = lick_sign(key, sha, payload)
        assert a == b

    def test_matches_pr10_envelope(self) -> None:
        """Signature envelope is ``{"canonical_sha256", "payload"}`` — the
        exact shape verified by PR-10's broadcast reconciliation."""
        key = b"sekret"
        payload = {"phase": "genesis", "ok": True}
        sha = canonical_sha256(payload)
        expected = hmac.new(
            key,
            json.dumps(
                {"canonical_sha256": sha, "payload": payload},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        assert lick_sign(key, sha, payload) == expected


class TestWriteEvidencePack:
    def test_writes_atomic(self, tmp_path: Path) -> None:
        key = b"k" * 32
        payload = {"phase": "test", "ok": True}
        sha = canonical_sha256(payload)
        sig = lick_sign(key, sha, payload)
        out = write_evidence_pack(tmp_path, "test-phase", payload, sha, sig)
        assert out.exists()
        assert out.name.startswith("test-phase-")
        assert out.name.endswith(".json")
        data = json.loads(out.read_text())
        assert data["canonical_sha256"] == sha
        assert data["lick_signature_hex"] == sig
        assert data["evidence"] == payload

    def test_path_traversal_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(SovereignEvidenceError, match="path separators"):
            write_evidence_pack(tmp_path, "../evil", {}, "x", "y")

    def test_empty_slug_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(SovereignEvidenceError):
            write_evidence_pack(tmp_path, "", {}, "x", "y")

    def test_slug_with_separators_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(SovereignEvidenceError):
            write_evidence_pack(tmp_path, "foo/bar", {}, "x", "y")

    def test_no_temp_leftovers_on_success(self, tmp_path: Path) -> None:
        key = b"k" * 32
        payload = {"ok": True}
        sha = canonical_sha256(payload)
        sig = lick_sign(key, sha, payload)
        write_evidence_pack(tmp_path, "foo", payload, sha, sig)
        # No dot-prefixed temp files should remain.
        stragglers = [p.name for p in tmp_path.iterdir() if p.name.startswith(".")]
        assert stragglers == []


class TestSealPhase:
    def test_full_roundtrip(self, tmp_path: Path) -> None:
        key = b"k" * 32
        payload = {"phase": "vault_check", "banks": 168, "regions": 8}
        result = seal_phase(key, tmp_path, "vault_check", payload)
        assert "canonical_sha256" in result
        assert "lick_signature_hex" in result
        assert "evidence_path" in result
        assert "sealed_at" in result
        # Verify the signature is actually real.
        expected_sig = lick_sign(key, result["canonical_sha256"], payload)
        assert result["lick_signature_hex"] == expected_sig
        # Verify the evidence pack was written.
        assert Path(result["evidence_path"]).exists()

    def test_different_keys_produce_different_sigs(self, tmp_path: Path) -> None:
        payload = {"phase": "x"}
        a = seal_phase(b"key_a" + b"\0" * 27, tmp_path, "a", payload)
        b = seal_phase(b"key_b" + b"\0" * 27, tmp_path, "b", payload)
        assert a["lick_signature_hex"] != b["lick_signature_hex"]
        # Same payload means same canonical_sha256 though.
        assert a["canonical_sha256"] == b["canonical_sha256"]


class TestEvidenceDir:
    def test_uses_env_override(self, tmp_path: Path) -> None:
        custom = tmp_path / "custom_dir"
        got = evidence_dir({"KORENET_SOVEREIGN_EVIDENCE_DIR": str(custom)})
        assert got == custom
        assert got.is_dir()

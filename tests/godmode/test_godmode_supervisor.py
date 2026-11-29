"""Unit tests for the Godmode Autonomous Master Supervisor (PR-12)."""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
from pathlib import Path
from typing import Any, Dict

import pytest

from korenet_infrastructure.godmode import (
    GodmodeAuthority,
    GodmodeConfigError,
    GodmodeSupervisor,
    GodmodeSupervisorError,
    PerpetualDaemonSpec,
    assert_sovereign_authority,
    resolve_lick_hmac_key,
)

# --------------------------------------------------------------------------- #
# Fixtures                                                                    #
# --------------------------------------------------------------------------- #
VALID_FP = "a" * 64
VALID_NONCE = "deadbeef" * 8  # 64 chars


def _base_env(**overrides: str) -> Dict[str, str]:
    env = {
        "LICK_HMAC_KEY": "0x" + "11" * 32,
        "KORENET_SOVEREIGN_AUTHORITY": "ASSERTED",
        "KORENET_GODMODE_TOGGLE": "ON",
        "KORENET_MTLS_CLIENT_FINGERPRINT": VALID_FP,
        "KORENET_MTLS_ALLOWED_FINGERPRINTS": VALID_FP,
        "KORENET_JWT_SUPERADMIN_SUBJECT": "bryan@korecollective.co.za",
        "KORENET_JWT_SUPERADMIN_ALLOWLIST": "bryan@korecollective.co.za,benjii@kore",
        "KORENET_QUANTUM_HANDSHAKE_NONCE": VALID_NONCE,
        "KORENET_UV_TIER": "VERIFIED",
    }
    env.update(overrides)
    return env


def _ok_genesis_report() -> Dict[str, Any]:
    return {
        "mode": "RECONCILE",
        "phases": [{"name": f"p{i}", "status": "COMPLETED"} for i in range(13)],
        "master_lick_signature": "deadbeef" * 8,
    }


# --------------------------------------------------------------------------- #
# resolve_lick_hmac_key                                                       #
# --------------------------------------------------------------------------- #
class TestResolveLickHmacKey:
    def test_0x_prefixed_hex_decodes_to_bytes(self):
        k = resolve_lick_hmac_key("0x" + "aa" * 16)
        assert k == b"\xaa" * 16

    def test_raw_hex_decodes_to_bytes(self):
        k = resolve_lick_hmac_key("bb" * 8)
        assert k == b"\xbb" * 8

    def test_non_hex_string_falls_back_to_utf8(self):
        k = resolve_lick_hmac_key("not-hex-gee")
        assert k == b"not-hex-gee"

    def test_empty_raises(self):
        with pytest.raises(GodmodeConfigError):
            resolve_lick_hmac_key("")

    def test_none_raises(self):
        with pytest.raises(GodmodeConfigError):
            resolve_lick_hmac_key(None)  # type: ignore[arg-type]

    def test_invalid_0x_hex_raises(self):
        with pytest.raises(GodmodeConfigError):
            resolve_lick_hmac_key("0xZZ")


# --------------------------------------------------------------------------- #
# assert_sovereign_authority                                                  #
# --------------------------------------------------------------------------- #
class TestAssertSovereignAuthority:
    def test_happy_path_returns_frozen_authority(self):
        auth = assert_sovereign_authority(env=_base_env())
        assert isinstance(auth, GodmodeAuthority)
        assert auth.sovereign_authority_asserted is True
        assert auth.godmode_toggle is True
        assert auth.mtls_client_fingerprint == VALID_FP
        assert auth.jwt_superadmin_subject == "bryan@korecollective.co.za"
        assert auth.uv_tier == "VERIFIED"
        # Nonce is hashed, never stored raw.
        assert (
            auth.quantum_handshake_nonce_sha256
            == hashlib.sha256(VALID_NONCE.encode()).hexdigest()
        )

    def test_missing_sovereign_authority_raises(self):
        with pytest.raises(GodmodeConfigError, match="SOVEREIGN_AUTHORITY"):
            assert_sovereign_authority(env=_base_env(KORENET_SOVEREIGN_AUTHORITY=""))

    def test_sovereign_authority_not_asserted_raises(self):
        with pytest.raises(GodmodeConfigError, match="ASSERTED"):
            assert_sovereign_authority(
                env=_base_env(KORENET_SOVEREIGN_AUTHORITY="true")
            )

    def test_godmode_toggle_off_raises(self):
        with pytest.raises(GodmodeConfigError, match="GODMODE_TOGGLE"):
            assert_sovereign_authority(env=_base_env(KORENET_GODMODE_TOGGLE="OFF"))

    def test_missing_mtls_fingerprint_raises(self):
        with pytest.raises(GodmodeConfigError, match="MTLS_CLIENT_FINGERPRINT"):
            assert_sovereign_authority(
                env=_base_env(KORENET_MTLS_CLIENT_FINGERPRINT="")
            )

    def test_malformed_mtls_fingerprint_raises(self):
        with pytest.raises(GodmodeConfigError, match="64-char"):
            assert_sovereign_authority(
                env=_base_env(KORENET_MTLS_CLIENT_FINGERPRINT="notahex")
            )

    def test_mtls_fingerprint_not_in_allow_list_raises(self):
        with pytest.raises(GodmodeConfigError, match="not in"):
            assert_sovereign_authority(
                env=_base_env(
                    KORENET_MTLS_ALLOWED_FINGERPRINTS="b" * 64,
                )
            )

    def test_empty_allow_list_raises(self):
        with pytest.raises(GodmodeConfigError, match="allow-list"):
            assert_sovereign_authority(
                env=_base_env(KORENET_MTLS_ALLOWED_FINGERPRINTS="")
            )

    def test_mtls_fingerprint_normalisation_strips_colons(self):
        colonised = ":".join(["aa"] * 32)
        auth = assert_sovereign_authority(
            env=_base_env(
                KORENET_MTLS_CLIENT_FINGERPRINT=colonised,
                KORENET_MTLS_ALLOWED_FINGERPRINTS="aa" * 32,
            )
        )
        assert auth.mtls_client_fingerprint == "aa" * 32

    def test_missing_jwt_subject_raises(self):
        with pytest.raises(GodmodeConfigError, match="JWT_SUPERADMIN_SUBJECT"):
            assert_sovereign_authority(env=_base_env(KORENET_JWT_SUPERADMIN_SUBJECT=""))

    def test_jwt_subject_not_in_allow_list_raises(self):
        with pytest.raises(GodmodeConfigError, match="not in"):
            assert_sovereign_authority(
                env=_base_env(KORENET_JWT_SUPERADMIN_SUBJECT="intruder@example.com")
            )

    def test_short_quantum_nonce_raises(self):
        with pytest.raises(GodmodeConfigError, match="QUANTUM_HANDSHAKE_NONCE"):
            assert_sovereign_authority(
                env=_base_env(KORENET_QUANTUM_HANDSHAKE_NONCE="tooshort")
            )

    def test_invalid_uv_tier_raises(self):
        with pytest.raises(GodmodeConfigError, match="UV_TIER"):
            assert_sovereign_authority(env=_base_env(KORENET_UV_TIER="OMNISCIENT"))

    def test_uv_tier_defaults_to_verified(self):
        env = _base_env()
        env.pop("KORENET_UV_TIER")
        auth = assert_sovereign_authority(env=env)
        assert auth.uv_tier == "VERIFIED"


# --------------------------------------------------------------------------- #
# Supervisor: config + lifecycle                                              #
# --------------------------------------------------------------------------- #
class TestSupervisorFailClosed:
    def test_missing_lick_key_raises(self, tmp_path: Path):
        env = _base_env()
        env["LICK_HMAC_KEY"] = ""
        with pytest.raises(GodmodeConfigError):
            GodmodeSupervisor(
                master_genesis_runner=_ok_genesis_report,
                env=env,
                output_dir=tmp_path,
            )

    def test_missing_authority_raises(self, tmp_path: Path):
        env = _base_env(KORENET_GODMODE_TOGGLE="off")
        with pytest.raises(GodmodeConfigError):
            GodmodeSupervisor(
                master_genesis_runner=_ok_genesis_report,
                env=env,
                output_dir=tmp_path,
            )

    def test_duplicate_daemon_names_raise(self, tmp_path: Path):
        spec = PerpetualDaemonSpec(
            name="dup",
            start=lambda _ev: {"ticks": 0},
        )
        with pytest.raises(GodmodeConfigError, match="Duplicate"):
            GodmodeSupervisor(
                master_genesis_runner=_ok_genesis_report,
                perpetual_daemons=[spec, spec],
                env=_base_env(),
                output_dir=tmp_path,
            )

    def test_negative_duration_raises(self, tmp_path: Path):
        with pytest.raises(GodmodeConfigError):
            GodmodeSupervisor(
                master_genesis_runner=_ok_genesis_report,
                env=_base_env(),
                output_dir=tmp_path,
                daemon_run_duration_s=-1,
            )


class TestSupervisorRun:
    def test_happy_path_without_daemons(self, tmp_path: Path):
        sup = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            env=_base_env(),
            output_dir=tmp_path,
        )
        report = sup.run()
        assert report.status == "COMPLETED"
        assert report.master_genesis["status"] == "NOT_EVIDENCED"  # truth-wave: no evidence of external genesis outcomes
        assert report.master_genesis["phase_count"] == 13
        assert report.daemons == []
        assert report.lick_signature
        assert report.supervisor_id == sup.supervisor_id

    def test_supervisor_id_deterministic_per_authority(self, tmp_path: Path):
        env = _base_env()
        clock_value = "2026-04-22T09:00:00.000000+00:00"
        sup1 = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            env=env,
            output_dir=tmp_path / "a",
            clock=lambda: clock_value,
        )
        sup2 = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            env=env,
            output_dir=tmp_path / "b",
            clock=lambda: clock_value,
        )
        assert sup1.supervisor_id == sup2.supervisor_id

    def test_lick_signature_matches_independent_verifier(self, tmp_path: Path):
        clock_value = "2026-04-22T10:00:00.000000+00:00"
        sup = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            env=_base_env(),
            output_dir=tmp_path,
            clock=lambda: clock_value,
        )
        report = sup.run()
        # Independent verifier using the same key + canonical bytes
        # must reproduce the signature byte-for-byte.
        independent = hmac.new(
            sup.hmac_key, report.canonical_bytes(), hashlib.sha256
        ).hexdigest()
        assert independent == report.lick_signature

    def test_report_persisted_to_disk(self, tmp_path: Path):
        sup = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            env=_base_env(),
            output_dir=tmp_path,
        )
        report = sup.run()
        path = tmp_path / f"godmode_supervisor_{report.supervisor_id}.json"
        assert path.exists()
        payload = json.loads(path.read_text())
        assert payload["lick_signature"] == report.lick_signature
        assert payload["status"] == "COMPLETED"

    def test_master_genesis_failure_halts_before_daemons(self, tmp_path: Path):
        def boom() -> Dict[str, Any]:
            raise RuntimeError("genesis-failed-hard")

        started = []

        def daemon_start(_ev: threading.Event) -> Dict[str, Any]:
            started.append("x")
            return {"ticks": 0}

        spec = PerpetualDaemonSpec(name="probe", start=daemon_start)

        sup = GodmodeSupervisor(
            master_genesis_runner=boom,
            perpetual_daemons=[spec],
            env=_base_env(),
            output_dir=tmp_path,
        )
        with pytest.raises(GodmodeSupervisorError, match="genesis-failed-hard"):
            sup.run()
        assert started == []  # daemon never launched

    def test_daemon_stop_event_is_propagated(self, tmp_path: Path):
        tick_counter = {"n": 0}
        observed_stop = threading.Event()

        def daemon_start(stop_event: threading.Event) -> Dict[str, Any]:
            while not stop_event.is_set():
                tick_counter["n"] += 1
                if tick_counter["n"] > 100_000:
                    raise AssertionError("daemon ran away")
                time.sleep(0.001)
            observed_stop.set()
            return {"ticks": tick_counter["n"]}

        spec = PerpetualDaemonSpec(name="ticker", start=daemon_start)
        sup = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            perpetual_daemons=[spec],
            env=_base_env(),
            output_dir=tmp_path,
            daemon_run_duration_s=0.05,
        )
        report = sup.run()

        assert observed_stop.is_set()
        assert report.status == "COMPLETED"
        assert report.daemons[0]["name"] == "ticker"
        assert report.daemons[0]["status"] == "NOT_EVIDENCED"  # truth-wave: daemon outcome not evidenced
        assert report.daemons[0]["result"]["ticks"] >= 1

    def test_daemon_failure_marks_supervisor_failed(self, tmp_path: Path):
        def bad_daemon(_ev: threading.Event) -> Dict[str, Any]:
            raise RuntimeError("daemon-bust")

        def good_daemon(stop_event: threading.Event) -> Dict[str, Any]:
            # Returns immediately so the supervisor doesn't block.
            return {"ticks": 1}

        specs = [
            PerpetualDaemonSpec(name="bad", start=bad_daemon),
            PerpetualDaemonSpec(name="good", start=good_daemon),
        ]
        sup = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            perpetual_daemons=specs,
            env=_base_env(),
            output_dir=tmp_path,
            daemon_run_duration_s=0.05,
        )
        with pytest.raises(GodmodeSupervisorError, match="bad"):
            sup.run()

    def test_spec_stop_callable_invoked(self, tmp_path: Path):
        stop_called = []

        def daemon_start(stop_event: threading.Event) -> Dict[str, Any]:
            stop_event.wait(5.0)
            return {"ticks": 0}

        def daemon_stop() -> None:
            stop_called.append("stop")

        spec = PerpetualDaemonSpec(
            name="stoppable",
            start=daemon_start,
            stop=daemon_stop,
        )
        sup = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            perpetual_daemons=[spec],
            env=_base_env(),
            output_dir=tmp_path,
            daemon_run_duration_s=0.05,
        )
        report = sup.run()
        assert stop_called == ["stop"]
        assert report.status == "COMPLETED"

    def test_master_genesis_non_dict_return_is_failure(self, tmp_path: Path):
        sup = GodmodeSupervisor(
            master_genesis_runner=lambda: "not-a-dict",  # type: ignore[return-value]
            env=_base_env(),
            output_dir=tmp_path,
        )
        with pytest.raises(GodmodeSupervisorError, match="did not return dict"):
            sup.run()

    def test_injected_hmac_key_overrides_env(self, tmp_path: Path):
        sup = GodmodeSupervisor(
            master_genesis_runner=_ok_genesis_report,
            env=_base_env(LICK_HMAC_KEY="ignored"),
            output_dir=tmp_path,
            hmac_key=b"\x01" * 32,
        )
        report = sup.run()
        expected = hmac.new(
            b"\x01" * 32, report.canonical_bytes(), hashlib.sha256
        ).hexdigest()
        assert report.lick_signature == expected

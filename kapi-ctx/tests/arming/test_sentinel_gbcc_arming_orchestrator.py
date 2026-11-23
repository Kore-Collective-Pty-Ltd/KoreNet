"""Unit tests for Sentinel + GBCC arming orchestrator (PR-15)."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import pytest

from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    ARMING_PHASE_GBCC,
    ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
    ARMING_PHASE_SENTINEL,
    ARMING_STATUS_FAILED,
    ARMING_STATUS_OK,
    ARMING_STATUS_SKIPPED,
    SentinelGbccArmingConfigError,
    SentinelGbccArmingError,
    SentinelGbccArmingOrchestrator,
    resolve_lick_hmac_key,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _base_env(hmac_raw: str = "0x" + "11" * 32) -> Dict[str, str]:
    return {
        "SENTINEL_ARM_ENDPOINT": "https://sentinel.korenet.cloud/arm",
        "SENTINEL_STATE_ENDPOINT": "https://sentinel.korenet.cloud/state",
        "GBCC_ARM_ENDPOINT": "https://gbcc.korenet.cloud/arm",
        "GBCC_STATE_ENDPOINT": "https://gbcc.korenet.cloud/state",
        "GOVERNANCE_STATE_ENDPOINT": "https://kors.korenet.cloud/governance",
        "ARMING_BEARER_TOKEN": "tkn-" + "a" * 32,
        "LICK_HMAC_KEY": hmac_raw,
        "ARMING_HTTP_TIMEOUT_SECONDS": "10",
    }


class _ScriptedCall:
    def __init__(self, status_code: int = 200, body: Any = None) -> None:
        self.status_code = status_code
        self.body = body if body is not None else {}


class _ScriptedHttp:
    """Records call args and returns scripted responses in URL+method order."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self._route: Dict[str, _ScriptedCall] = {}

    def register(self, url: str, method: str, call: _ScriptedCall) -> None:
        self._route[f"{method.upper()} {url}"] = call

    def __call__(
        self,
        url: str,
        method: str,
        headers: Optional[Mapping[str, str]],
        body: Optional[bytes],
        timeout_seconds: float,
    ) -> Dict[str, Any]:
        key = f"{method.upper()} {url}"
        self.calls.append(
            {
                "url": url,
                "method": method.upper(),
                "headers": dict(headers or {}),
                "body": body,
                "timeout_seconds": timeout_seconds,
            }
        )
        if key not in self._route:
            return {"status_code": 500, "headers": {}, "body": b"unrouted"}
        call = self._route[key]
        body_bytes = (
            call.body
            if isinstance(call.body, (bytes, bytearray))
            else json.dumps(call.body).encode("utf-8")
        )
        return {"status_code": call.status_code, "headers": {}, "body": body_bytes}


def _fixed_clock() -> datetime:
    return datetime(2026, 4, 21, 20, 27, 0, tzinfo=timezone.utc)


def _register_happy_path(http: _ScriptedHttp) -> None:
    http.register(
        "https://sentinel.korenet.cloud/arm",
        "PUT",
        _ScriptedCall(200, {"ok": True}),
    )
    http.register(
        "https://sentinel.korenet.cloud/state",
        "GET",
        _ScriptedCall(200, {"state": "ARMED", "mode": "LIVE"}),
    )
    http.register(
        "https://gbcc.korenet.cloud/arm",
        "PUT",
        _ScriptedCall(200, {"ok": True}),
    )
    http.register(
        "https://gbcc.korenet.cloud/state",
        "GET",
        _ScriptedCall(200, {"state": "ARMED", "mode": "AGGRESSIVE"}),
    )
    http.register(
        "https://kors.korenet.cloud/governance",
        "GET",
        _ScriptedCall(
            200,
            {
                "sentinel": "ACTIVE",
                "gbcc": "ACTIVE",
                "kors": "ACTIVE",
                "global_autonomy_state": "ACTIVE",
            },
        ),
    )


def _build(
    *,
    env: Optional[Dict[str, str]] = None,
    http: Optional[_ScriptedHttp] = None,
    tmp_path: Optional[Path] = None,
) -> SentinelGbccArmingOrchestrator:
    return SentinelGbccArmingOrchestrator(
        env=env or _base_env(),
        http_caller=http,
        clock=_fixed_clock,
        evidence_dir=tmp_path,
    )


# ---------------------------------------------------------------------------
# resolve_lick_hmac_key
# ---------------------------------------------------------------------------


class TestResolveLickHmacKey:
    def test_zero_x_hex(self) -> None:
        key = resolve_lick_hmac_key("0x" + "ab" * 32)
        assert key == b"\xab" * 32

    def test_pure_hex(self) -> None:
        key = resolve_lick_hmac_key("cd" * 32)
        assert key == b"\xcd" * 32

    def test_utf8_fallback_odd_length(self) -> None:
        assert resolve_lick_hmac_key("abc") == b"abc"

    def test_utf8_fallback_even_length_not_hex(self) -> None:
        # Even length, non-hex chars → utf-8 fallback
        assert resolve_lick_hmac_key("ghij") == b"ghij"

    def test_empty_rejected(self) -> None:
        with pytest.raises(SentinelGbccArmingConfigError):
            resolve_lick_hmac_key("   ")

    def test_non_string_rejected(self) -> None:
        with pytest.raises(SentinelGbccArmingConfigError):
            resolve_lick_hmac_key(b"bytes-input")  # type: ignore[arg-type]

    def test_bad_0x_hex_rejected(self) -> None:
        with pytest.raises(SentinelGbccArmingConfigError):
            resolve_lick_hmac_key("0xzz")


# ---------------------------------------------------------------------------
# Configuration validation
# ---------------------------------------------------------------------------


class TestConfig:
    def test_missing_sentinel_arm(self) -> None:
        env = _base_env()
        env.pop("SENTINEL_ARM_ENDPOINT")
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=env)

    def test_missing_gbcc_state(self) -> None:
        env = _base_env()
        env.pop("GBCC_STATE_ENDPOINT")
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=env)

    def test_missing_token(self) -> None:
        env = _base_env()
        env.pop("ARMING_BEARER_TOKEN")
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=env)

    def test_missing_hmac(self) -> None:
        env = _base_env()
        env.pop("LICK_HMAC_KEY")
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=env)

    def test_non_http_endpoint_rejected(self) -> None:
        env = _base_env()
        env["SENTINEL_ARM_ENDPOINT"] = "ftp://nope"
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=env)

    def test_timeout_out_of_range(self) -> None:
        env = _base_env()
        env["ARMING_HTTP_TIMEOUT_SECONDS"] = "500"
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=env)

    def test_timeout_non_numeric(self) -> None:
        env = _base_env()
        env["ARMING_HTTP_TIMEOUT_SECONDS"] = "abc"
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=env)

    def test_explicit_hmac_override_must_be_bytes(self) -> None:
        with pytest.raises(SentinelGbccArmingConfigError):
            SentinelGbccArmingOrchestrator(env=_base_env(), hmac_key=b"")


# ---------------------------------------------------------------------------
# Happy path end-to-end
# ---------------------------------------------------------------------------


class TestRunAllGreen:
    def test_full_chain_ok(self, tmp_path: Path) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http, tmp_path=tmp_path)
        result = orch.run()

        assert result.summary["overall_status"] == ARMING_STATUS_OK
        assert result.autonomy is not None
        assert result.autonomy.is_fully_active
        assert result.autonomy.global_autonomy_state == "ACTIVE"
        assert all(p.status == ARMING_STATUS_OK for p in result.phase_results)
        assert [p.phase for p in result.phase_results] == [
            ARMING_PHASE_SENTINEL,
            ARMING_PHASE_GBCC,
            ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
        ]

        # 5 HTTP calls: 2 PUTs + 3 GETs
        assert len(http.calls) == 5
        assert {c["method"] for c in http.calls} == {"PUT", "GET"}

        # Evidence persisted atomically
        assert result.evidence_path is not None
        evidence = json.loads(Path(result.evidence_path).read_text())
        assert evidence["evidence_sha256"] == result.evidence_sha256
        assert evidence["evidence_signature"] == result.evidence_signature
        # Verify signature is HMAC-SHA256 over canonical envelope
        canonical = json.dumps(
            evidence["envelope"], sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        expected = hmac.new(b"\x11" * 32, canonical, hashlib.sha256).hexdigest()
        assert expected == result.evidence_signature
        assert hashlib.sha256(canonical).hexdigest() == result.evidence_sha256

    def test_run_id_is_lowercase_uuid(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http)
        result = orch.run()
        assert result.run_id == result.run_id.lower()
        # UUID4 shape: 8-4-4-4-12
        parts = result.run_id.split("-")
        assert [len(p) for p in parts] == [8, 4, 4, 4, 12]

    def test_signed_requests_carry_bearer_and_signature(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http)
        orch.run()
        for call in http.calls:
            assert call["headers"]["Authorization"].startswith("Bearer ")
            assert call["headers"]["X-LICK-Signature-Algo"] == "HMAC-SHA256"
            assert len(call["headers"]["X-LICK-Signature"]) == 64

    def test_put_body_is_canonical_json(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http)
        orch.run()
        put_calls = [c for c in http.calls if c["method"] == "PUT"]
        assert len(put_calls) == 2
        for c in put_calls:
            body = c["body"]
            assert body is not None
            # Canonical JSON: no spaces between separators
            text = body.decode("utf-8")
            assert ", " not in text
            assert ": " not in text
            # Verify the signature matches
            expected = hmac.new(b"\x11" * 32, body, hashlib.sha256).hexdigest()
            assert c["headers"]["X-LICK-Signature"] == expected


# ---------------------------------------------------------------------------
# Short-circuit / fail-closed behaviours
# ---------------------------------------------------------------------------


class TestShortCircuits:
    def test_sentinel_arm_non_2xx_fails_and_skips_rest(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://sentinel.korenet.cloud/arm",
            "PUT",
            _ScriptedCall(503, {"err": "bad"}),
        )
        orch = _build(http=http)
        result = orch.run()

        assert result.summary["overall_status"] == ARMING_STATUS_FAILED
        assert result.phase_results[0].status == ARMING_STATUS_FAILED
        assert result.phase_results[1].status == ARMING_STATUS_SKIPPED
        assert result.phase_results[2].status == ARMING_STATUS_SKIPPED
        assert result.autonomy is None

    def test_sentinel_state_not_armed_fails(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://sentinel.korenet.cloud/state",
            "GET",
            _ScriptedCall(200, {"state": "PENDING"}),
        )
        orch = _build(http=http)
        result = orch.run()
        assert result.phase_results[0].status == ARMING_STATUS_FAILED
        assert "ARMED" in (result.phase_results[0].error or "")
        assert result.phase_results[1].status == ARMING_STATUS_SKIPPED
        assert result.phase_results[2].status == ARMING_STATUS_SKIPPED

    def test_gbcc_state_not_armed_fails_and_skips_verify(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://gbcc.korenet.cloud/state",
            "GET",
            _ScriptedCall(200, {"state": "DISARMED"}),
        )
        orch = _build(http=http)
        result = orch.run()
        assert result.phase_results[0].status == ARMING_STATUS_OK
        assert result.phase_results[1].status == ARMING_STATUS_FAILED
        assert result.phase_results[2].status == ARMING_STATUS_SKIPPED

    def test_verify_missing_key_fails(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://kors.korenet.cloud/governance",
            "GET",
            _ScriptedCall(
                200,
                {
                    "sentinel": "ACTIVE",
                    "gbcc": "ACTIVE",
                    # kors missing
                    "global_autonomy_state": "ACTIVE",
                },
            ),
        )
        orch = _build(http=http)
        result = orch.run()
        assert result.phase_results[2].status == ARMING_STATUS_FAILED
        assert "kors" in (result.phase_results[2].error or "")
        assert result.autonomy is None

    def test_verify_component_not_active_fails(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://kors.korenet.cloud/governance",
            "GET",
            _ScriptedCall(
                200,
                {
                    "sentinel": "ACTIVE",
                    "gbcc": "STANDBY",
                    "kors": "ACTIVE",
                    "global_autonomy_state": "ACTIVE",
                },
            ),
        )
        orch = _build(http=http)
        result = orch.run()
        assert result.phase_results[2].status == ARMING_STATUS_FAILED
        assert result.summary["overall_status"] == ARMING_STATUS_FAILED

    def test_verify_global_state_not_active_fails(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://kors.korenet.cloud/governance",
            "GET",
            _ScriptedCall(
                200,
                {
                    "sentinel": "ACTIVE",
                    "gbcc": "ACTIVE",
                    "kors": "ACTIVE",
                    "global_autonomy_state": "DEGRADED",
                },
            ),
        )
        orch = _build(http=http)
        result = orch.run()
        assert result.phase_results[2].status == ARMING_STATUS_FAILED
        assert result.summary["overall_status"] == ARMING_STATUS_FAILED

    def test_unparseable_json_response_fails_gracefully(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://sentinel.korenet.cloud/state",
            "GET",
            _ScriptedCall(200, b"<html>not json</html>"),
        )
        orch = _build(http=http)
        result = orch.run()
        assert result.phase_results[0].status == ARMING_STATUS_FAILED
        assert "JSON" in (result.phase_results[0].error or "")

    def test_non_dict_response_fails(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        http.register(
            "https://sentinel.korenet.cloud/state",
            "GET",
            _ScriptedCall(200, ["not", "a", "dict"]),
        )
        orch = _build(http=http)
        result = orch.run()
        assert result.phase_results[0].status == ARMING_STATUS_FAILED


# ---------------------------------------------------------------------------
# Sentinel/GBCC payload correctness
# ---------------------------------------------------------------------------


class TestArmingPayloads:
    def test_sentinel_payload_includes_all_six_tiers(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http)
        orch.run()
        arm_call = next(
            c
            for c in http.calls
            if c["url"].endswith("/sentinel.korenet.cloud/arm")
            or c["url"].endswith("sentinel.korenet.cloud/arm")
        )
        body = json.loads(arm_call["body"].decode("utf-8"))
        assert body["mode"] == "LIVE"
        tiers = body["tier_policy"]
        assert [t["tier"] for t in tiers] == [0, 1, 2, 3, 4, 5]
        assert tiers[5]["human_gate_required"] is True
        assert tiers[5]["auto"] is False

    def test_gbcc_payload_covers_all_seven_banks(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http)
        orch.run()
        arm_call = next(
            c
            for c in http.calls
            if "gbcc.korenet.cloud/arm" in c["url"] and c["method"] == "PUT"
        )
        body = json.loads(arm_call["body"].decode("utf-8"))
        banks = {p["bank"] for p in body["bank_policies"]}
        assert banks == {
            "FNB",
            "ABSA",
            "CAPITEC",
            "DEUTSCHE",
            "ABN_AMRO",
            "JPMORGAN",
            "CITIBANK",
        }
        assert body["mode"] == "AGGRESSIVE"
        capitec = next(p for p in body["bank_policies"] if p["bank"] == "CAPITEC")
        assert capitec["sla_posting_max_hours"] == 2
        assert capitec["risk_class"] == "VERY_HIGH"


# ---------------------------------------------------------------------------
# Evidence atomicity / determinism
# ---------------------------------------------------------------------------


class TestEvidence:
    def test_evidence_uses_atomic_rename(self, tmp_path: Path) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http, tmp_path=tmp_path)
        result = orch.run()
        # No .tmp file should remain in the directory
        leftovers = list(tmp_path.glob("*.tmp"))
        assert leftovers == []
        assert Path(result.evidence_path).exists()

    def test_evidence_signature_independently_verifiable(self) -> None:
        http = _ScriptedHttp()
        _register_happy_path(http)
        orch = _build(http=http)
        result = orch.run()
        envelope = {
            "run_id": result.run_id,
            "started_at": result.started_at,
            "finished_at": result.finished_at,
            "phases": [
                {
                    "phase": p.phase,
                    "status": p.status,
                    "started_at": p.started_at,
                    "finished_at": p.finished_at,
                    "details": p.details,
                    "error": p.error,
                }
                for p in result.phase_results
            ],
            "autonomy": {
                "sentinel_state": result.autonomy.sentinel_state,
                "gbcc_state": result.autonomy.gbcc_state,
                "kors_state": result.autonomy.kors_state,
                "global_autonomy_state": result.autonomy.global_autonomy_state,
                "is_fully_active": result.autonomy.is_fully_active,
            },
            "summary": result.summary,
        }
        canonical = json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        assert hashlib.sha256(canonical).hexdigest() == result.evidence_sha256
        assert (
            hmac.new(b"\x11" * 32, canonical, hashlib.sha256).hexdigest()
            == result.evidence_signature
        )

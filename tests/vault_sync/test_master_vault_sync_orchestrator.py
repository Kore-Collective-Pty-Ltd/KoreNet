"""Unit tests for MasterVaultSyncOrchestrator (PR-13).

Stdlib-only; no network; HTTP caller is always injected.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import pytest

from korenet_infrastructure.vault_sync.master_vault_sync_orchestrator import (
    CORRIDOR_BOTH_HIGH,
    CORRIDOR_BOTH_LOW,
    CORRIDOR_DEST_HIGH,
    CORRIDOR_ERROR,
    CORRIDOR_IN_SYNC,
    CORRIDOR_SOURCE_HIGH,
    VAULT_DRIFT_ERROR,
    VAULT_DRIFT_MATCH,
    VAULT_DRIFT_OVER,
    VAULT_DRIFT_UNDER,
    Corridor,
    MasterVaultSyncError,
    MasterVaultSyncOrchestrator,
    Vault,
    VaultStateStore,
    _canonical_bytes,
    _classify_corridor,
    resolve_lick_hmac_key,
)

# ─────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────


FIXED_TS = datetime(2025, 4, 21, 20, 30, 0, tzinfo=timezone.utc)


def _fixed_clock() -> datetime:
    return FIXED_TS


def _base_env(**overrides: str) -> Dict[str, str]:
    env = {
        "VAULT_SYNC_STATE_ENDPOINT": "https://vaults.korenet.cloud/v1/state",
        "LICK_HMAC_KEY": "0x" + "11" * 32,
        "VAULT_SYNC_INTERVAL_SECONDS": "0.001",
        "VAULT_SYNC_HTTP_TIMEOUT_SECONDS": "1.0",
    }
    env.update(overrides)
    return env


def _vault(
    vault_id: str = "V1",
    vault_type: str = "TREASURY",
    custodian: str = "Standard Bank",
    currency: str = "ZAR",
    expected: int = 1_000_000,
) -> Vault:
    return Vault(
        vault_id=vault_id,
        vault_type=vault_type,
        custodian=custodian,
        currency=currency,
        expected_balance_minor=expected,
    )


def _corridor(
    corridor_id: str = "C1",
    src: str = "V1",
    dst: str = "V2",
) -> Corridor:
    return Corridor(
        corridor_id=corridor_id,
        source_vault_id=src,
        destination_vault_id=dst,
        description="test corridor",
    )


class FakeHttp:
    """Deterministic HTTP caller: url→response (or exception)."""

    def __init__(self, responses: Dict[str, Any]) -> None:
        self._responses = responses
        self.calls: List[str] = []

    def __call__(self, url: str, timeout: float) -> Dict[str, Any]:
        self.calls.append(url)
        if url not in self._responses:
            raise MasterVaultSyncError(f"no fake response for {url}")
        resp = self._responses[url]
        if isinstance(resp, Exception):
            raise resp
        return dict(resp)


def _build(
    tmp_path: Path,
    *,
    vaults=None,
    corridors=None,
    responses=None,
    env_overrides=None,
    include_evidence: bool = True,
) -> tuple:
    store = VaultStateStore(tmp_path / "state" / "vault_state.json")
    http = FakeHttp(responses or {})
    env = _base_env(**(env_overrides or {}))
    evidence_dir = tmp_path / "evidence" if include_evidence else None
    orch = MasterVaultSyncOrchestrator(
        state_store=store,
        vaults=vaults,
        corridors=corridors,
        http_caller=http,
        env=env,
        clock=_fixed_clock,
        evidence_dir=evidence_dir,
    )
    return orch, store, http


# ─────────────────────────────────────────────────────────────────────
# resolve_lick_hmac_key
# ─────────────────────────────────────────────────────────────────────


class TestResolveLickHmacKey:
    def test_0x_hex_decodes(self) -> None:
        key = resolve_lick_hmac_key("0xdeadbeef")
        assert key == bytes.fromhex("deadbeef")

    def test_raw_hex_decodes(self) -> None:
        key = resolve_lick_hmac_key("deadbeef")
        assert key == bytes.fromhex("deadbeef")

    def test_non_hex_utf8_fallback(self) -> None:
        assert resolve_lick_hmac_key("hello") == b"hello"

    def test_empty_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            resolve_lick_hmac_key("")

    def test_invalid_0x_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            resolve_lick_hmac_key("0xzz")


# ─────────────────────────────────────────────────────────────────────
# Corridor classification
# ─────────────────────────────────────────────────────────────────────


class TestClassifyCorridor:
    @pytest.mark.parametrize(
        "src, dst, expected",
        [
            (VAULT_DRIFT_MATCH, VAULT_DRIFT_MATCH, CORRIDOR_IN_SYNC),
            (VAULT_DRIFT_OVER, VAULT_DRIFT_OVER, CORRIDOR_BOTH_HIGH),
            (VAULT_DRIFT_UNDER, VAULT_DRIFT_UNDER, CORRIDOR_BOTH_LOW),
            (VAULT_DRIFT_OVER, VAULT_DRIFT_MATCH, CORRIDOR_SOURCE_HIGH),
            (VAULT_DRIFT_OVER, VAULT_DRIFT_UNDER, CORRIDOR_SOURCE_HIGH),
            (VAULT_DRIFT_MATCH, VAULT_DRIFT_OVER, CORRIDOR_DEST_HIGH),
            (VAULT_DRIFT_UNDER, VAULT_DRIFT_OVER, CORRIDOR_DEST_HIGH),
            (VAULT_DRIFT_UNDER, VAULT_DRIFT_MATCH, CORRIDOR_BOTH_LOW),
            (VAULT_DRIFT_MATCH, VAULT_DRIFT_UNDER, CORRIDOR_BOTH_LOW),
            (VAULT_DRIFT_ERROR, VAULT_DRIFT_MATCH, CORRIDOR_ERROR),
            (VAULT_DRIFT_MATCH, VAULT_DRIFT_ERROR, CORRIDOR_ERROR),
            (VAULT_DRIFT_ERROR, VAULT_DRIFT_ERROR, CORRIDOR_ERROR),
        ],
    )
    def test_classification_matrix(self, src: str, dst: str, expected: str) -> None:
        assert _classify_corridor(src, dst) == expected


# ─────────────────────────────────────────────────────────────────────
# Vault / Corridor dataclass validation
# ─────────────────────────────────────────────────────────────────────


class TestVaultValidation:
    def test_empty_id_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            Vault(
                vault_id="",
                vault_type="TREASURY",
                custodian="x",
                currency="ZAR",
                expected_balance_minor=0,
            )

    def test_bad_type_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            Vault(
                vault_id="V1",
                vault_type="NOT_A_REAL_TYPE",
                custodian="x",
                currency="ZAR",
                expected_balance_minor=0,
            )

    def test_bad_currency_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            Vault(
                vault_id="V1",
                vault_type="TREASURY",
                custodian="x",
                currency="ZARX",
                expected_balance_minor=0,
            )

    def test_negative_expected_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            Vault(
                vault_id="V1",
                vault_type="TREASURY",
                custodian="x",
                currency="ZAR",
                expected_balance_minor=-1,
            )


class TestCorridorValidation:
    def test_same_src_dst_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            Corridor(
                corridor_id="C1",
                source_vault_id="V1",
                destination_vault_id="V1",
            )

    def test_empty_id_raises(self) -> None:
        with pytest.raises(MasterVaultSyncError):
            Corridor(
                corridor_id="",
                source_vault_id="V1",
                destination_vault_id="V2",
            )


# ─────────────────────────────────────────────────────────────────────
# Fail-closed orchestrator construction
# ─────────────────────────────────────────────────────────────────────


class TestOrchestratorFailClosed:
    def test_missing_state_endpoint_raises(self, tmp_path: Path) -> None:
        env = _base_env()
        env.pop("VAULT_SYNC_STATE_ENDPOINT")
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "s.json"),
                vaults=[_vault()],
                corridors=[],
                http_caller=FakeHttp({}),
                env=env,
            )

    def test_missing_lick_key_raises(self, tmp_path: Path) -> None:
        env = _base_env()
        env.pop("LICK_HMAC_KEY")
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "s.json"),
                vaults=[_vault()],
                corridors=[],
                http_caller=FakeHttp({}),
                env=env,
            )

    def test_no_vaults_and_no_registry_raises(self, tmp_path: Path) -> None:
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "s.json"),
                vaults=[],
                corridors=[],
                http_caller=FakeHttp({}),
                env=_base_env(),
            )

    def test_corridor_missing_vault_raises(self, tmp_path: Path) -> None:
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "s.json"),
                vaults=[_vault("V1")],
                corridors=[
                    Corridor(
                        corridor_id="C1",
                        source_vault_id="V1",
                        destination_vault_id="V_MISSING",
                    )
                ],
                http_caller=FakeHttp({}),
                env=_base_env(),
            )

    def test_duplicate_vault_id_raises(self, tmp_path: Path) -> None:
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "s.json"),
                vaults=[_vault("V1"), _vault("V1")],
                corridors=[],
                http_caller=FakeHttp({}),
                env=_base_env(),
            )

    def test_tolerance_out_of_range_raises(self, tmp_path: Path) -> None:
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "s.json"),
                vaults=[_vault()],
                corridors=[],
                http_caller=FakeHttp({}),
                env=_base_env(VAULT_SYNC_DRIFT_TOLERANCE_BPS="20000"),
            )


# ─────────────────────────────────────────────────────────────────────
# run_tick — happy paths
# ─────────────────────────────────────────────────────────────────────


class TestRunTick:
    def test_all_match(self, tmp_path: Path) -> None:
        v1 = _vault("V1", expected=1_000_000)
        v2 = _vault("V2", expected=2_000_000)
        c = _corridor("C1", "V1", "V2")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_000_000,
                "currency": "ZAR",
                "status": "ACTIVE",
            },
            "https://vaults.korenet.cloud/v1/state/V2": {
                "balance_minor": 2_000_000,
                "currency": "ZAR",
                "status": "ACTIVE",
            },
        }
        orch, store, http = _build(
            tmp_path,
            vaults=[v1, v2],
            corridors=[c],
            responses=responses,
        )
        result = orch.run_tick()
        assert result.tick_id == "vsync-20250421T203000Z"
        assert len(result.vault_reconciliations) == 2
        assert all(r.drift == VAULT_DRIFT_MATCH for r in result.vault_reconciliations)
        assert len(result.corridor_reconciliations) == 1
        assert result.corridor_reconciliations[0].corridor_drift == CORRIDOR_IN_SYNC
        assert result.summary["vault_MATCH"] == 2
        assert result.summary["corridor_IN_SYNC"] == 1
        # state store populated
        assert set(store.all().keys()) == {"V1", "V2"}
        assert store.get("V1")["drift"] == VAULT_DRIFT_MATCH

    def test_source_high(self, tmp_path: Path) -> None:
        v1 = _vault("V1", expected=1_000_000)
        v2 = _vault("V2", expected=2_000_000)
        c = _corridor("C1", "V1", "V2")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_500_000,
                "currency": "ZAR",
            },
            "https://vaults.korenet.cloud/v1/state/V2": {
                "balance_minor": 2_000_000,
                "currency": "ZAR",
            },
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1, v2],
            corridors=[c],
            responses=responses,
        )
        result = orch.run_tick()
        v1_rec = next(
            r for r in result.vault_reconciliations if r.vault.vault_id == "V1"
        )
        v2_rec = next(
            r for r in result.vault_reconciliations if r.vault.vault_id == "V2"
        )
        assert v1_rec.drift == VAULT_DRIFT_OVER
        assert v1_rec.delta_minor == 500_000
        assert v2_rec.drift == VAULT_DRIFT_MATCH
        assert result.corridor_reconciliations[0].corridor_drift == CORRIDOR_SOURCE_HIGH

    def test_transport_error_marks_error(self, tmp_path: Path) -> None:
        v1 = _vault("V1")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": MasterVaultSyncError(
                "connection refused"
            ),
        }
        orch, store, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
        )
        result = orch.run_tick()
        rec = result.vault_reconciliations[0]
        assert rec.drift == VAULT_DRIFT_ERROR
        assert rec.observation.error is not None
        assert "connection refused" in rec.observation.error
        assert store.get("V1")["drift"] == VAULT_DRIFT_ERROR

    def test_currency_mismatch_is_error(self, tmp_path: Path) -> None:
        v1 = _vault("V1", currency="ZAR")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_000_000,
                "currency": "USD",
            },
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
        )
        result = orch.run_tick()
        rec = result.vault_reconciliations[0]
        assert rec.drift == VAULT_DRIFT_ERROR
        assert "currency mismatch" in rec.observation.error

    def test_missing_balance_field_is_error(self, tmp_path: Path) -> None:
        v1 = _vault("V1")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {"currency": "ZAR"},
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
        )
        result = orch.run_tick()
        assert result.vault_reconciliations[0].drift == VAULT_DRIFT_ERROR

    def test_tolerance_bps_absorbs_small_delta(self, tmp_path: Path) -> None:
        v1 = _vault("V1", expected=1_000_000)
        # 50 bps tolerance = 5000 minor units
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_004_000,
                "currency": "ZAR",
            },
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
            env_overrides={"VAULT_SYNC_DRIFT_TOLERANCE_BPS": "50"},
        )
        result = orch.run_tick()
        assert result.vault_reconciliations[0].drift == VAULT_DRIFT_MATCH

    def test_evidence_signature_matches_independent_hmac(self, tmp_path: Path) -> None:
        v1 = _vault("V1")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_000_000,
                "currency": "ZAR",
            },
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
        )
        result = orch.run_tick()
        canonical = _canonical_bytes(result.canonical_payload())
        expected_sig = hmac.new(
            resolve_lick_hmac_key("0x" + "11" * 32),
            canonical,
            hashlib.sha256,
        ).hexdigest()
        expected_sha = hashlib.sha256(canonical).hexdigest()
        assert result.evidence_signature == expected_sig
        assert result.evidence_sha256 == expected_sha

    def test_evidence_pack_persisted(self, tmp_path: Path) -> None:
        v1 = _vault("V1")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_000_000,
                "currency": "ZAR",
            },
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
        )
        result = orch.run_tick()
        assert result.evidence_path is not None
        envelope = json.loads(Path(result.evidence_path).read_text())
        assert envelope["evidence_algorithm"] == "HMAC-SHA256"
        assert envelope["evidence_signature"] == result.evidence_signature
        assert envelope["evidence_sha256"] == result.evidence_sha256

    def test_injected_hmac_key_overrides_env(self, tmp_path: Path) -> None:
        v1 = _vault("V1")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_000_000,
                "currency": "ZAR",
            },
        }
        store = VaultStateStore(tmp_path / "state.json")
        http = FakeHttp(responses)
        orch = MasterVaultSyncOrchestrator(
            state_store=store,
            vaults=[v1],
            corridors=[],
            http_caller=http,
            env=_base_env(LICK_HMAC_KEY="IGNORED"),
            clock=_fixed_clock,
            evidence_dir=tmp_path / "ev",
            hmac_key=b"injected-key",
        )
        result = orch.run_tick()
        canonical = _canonical_bytes(result.canonical_payload())
        expected = hmac.new(b"injected-key", canonical, hashlib.sha256).hexdigest()
        assert result.evidence_signature == expected


# ─────────────────────────────────────────────────────────────────────
# run_forever
# ─────────────────────────────────────────────────────────────────────


class TestRunForever:
    def test_stops_on_event(self, tmp_path: Path) -> None:
        v1 = _vault("V1")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_000_000,
                "currency": "ZAR",
            },
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
        )
        stop = threading.Event()

        def _stop_after_one() -> None:
            # Give one tick, then stop.
            import time as _t

            _t.sleep(0.05)
            stop.set()

        t = threading.Thread(target=_stop_after_one, daemon=True)
        t.start()
        results = orch.run_forever(stop, max_ticks=5)
        t.join(timeout=2.0)
        assert len(results) >= 1
        assert len(results) <= 5

    def test_max_ticks_honoured(self, tmp_path: Path) -> None:
        v1 = _vault("V1")
        responses = {
            "https://vaults.korenet.cloud/v1/state/V1": {
                "balance_minor": 1_000_000,
                "currency": "ZAR",
            },
        }
        orch, _, _ = _build(
            tmp_path,
            vaults=[v1],
            corridors=[],
            responses=responses,
        )
        stop = threading.Event()
        results = orch.run_forever(stop, max_ticks=2)
        assert len(results) == 2


# ─────────────────────────────────────────────────────────────────────
# Registry loading
# ─────────────────────────────────────────────────────────────────────


class TestRegistryLoading:
    def test_load_via_env_file(self, tmp_path: Path) -> None:
        registry = {
            "vaults": [
                {
                    "vault_id": "V1",
                    "vault_type": "TREASURY",
                    "custodian": "Standard Bank",
                    "currency": "ZAR",
                    "expected_balance_minor": 1_000_000,
                }
            ],
            "corridors": [],
        }
        registry_path = tmp_path / "registry.json"
        registry_path.write_text(json.dumps(registry))
        env = _base_env(VAULT_SYNC_REGISTRY_FILE=str(registry_path))
        orch = MasterVaultSyncOrchestrator(
            state_store=VaultStateStore(tmp_path / "state.json"),
            http_caller=FakeHttp({}),
            env=env,
            clock=_fixed_clock,
        )
        assert len(orch.vaults) == 1
        assert orch.vaults[0].vault_id == "V1"

    def test_registry_corridor_references_missing_vault_raises(
        self, tmp_path: Path
    ) -> None:
        registry = {
            "vaults": [
                {
                    "vault_id": "V1",
                    "vault_type": "TREASURY",
                    "custodian": "x",
                    "currency": "ZAR",
                    "expected_balance_minor": 0,
                }
            ],
            "corridors": [
                {
                    "corridor_id": "C1",
                    "source_vault_id": "V1",
                    "destination_vault_id": "NO_SUCH_VAULT",
                }
            ],
        }
        registry_path = tmp_path / "registry.json"
        registry_path.write_text(json.dumps(registry))
        env = _base_env(VAULT_SYNC_REGISTRY_FILE=str(registry_path))
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "state.json"),
                http_caller=FakeHttp({}),
                env=env,
                clock=_fixed_clock,
            )

    def test_registry_duplicate_vault_raises(self, tmp_path: Path) -> None:
        registry = {
            "vaults": [
                {
                    "vault_id": "V1",
                    "vault_type": "TREASURY",
                    "custodian": "x",
                    "currency": "ZAR",
                    "expected_balance_minor": 0,
                },
                {
                    "vault_id": "V1",
                    "vault_type": "NOSTRO",
                    "custodian": "y",
                    "currency": "USD",
                    "expected_balance_minor": 0,
                },
            ],
            "corridors": [],
        }
        registry_path = tmp_path / "registry.json"
        registry_path.write_text(json.dumps(registry))
        env = _base_env(VAULT_SYNC_REGISTRY_FILE=str(registry_path))
        with pytest.raises(MasterVaultSyncError):
            MasterVaultSyncOrchestrator(
                state_store=VaultStateStore(tmp_path / "state.json"),
                http_caller=FakeHttp({}),
                env=env,
                clock=_fixed_clock,
            )


# ─────────────────────────────────────────────────────────────────────
# State store
# ─────────────────────────────────────────────────────────────────────


class TestVaultStateStore:
    def test_round_trip(self, tmp_path: Path) -> None:
        p = tmp_path / "state" / "vs.json"
        store = VaultStateStore(p)
        store.update("V1", {"balance_minor": 100, "drift": VAULT_DRIFT_MATCH})
        assert store.get("V1")["drift"] == VAULT_DRIFT_MATCH
        # new instance should re-read from disk
        store2 = VaultStateStore(p)
        assert store2.get("V1")["drift"] == VAULT_DRIFT_MATCH

    def test_invalid_file_raises(self, tmp_path: Path) -> None:
        p = tmp_path / "s.json"
        p.write_text("not valid json")
        with pytest.raises(MasterVaultSyncError):
            VaultStateStore(p)

    def test_non_object_top_level_raises(self, tmp_path: Path) -> None:
        p = tmp_path / "s.json"
        p.write_text("[]")
        with pytest.raises(MasterVaultSyncError):
            VaultStateStore(p)

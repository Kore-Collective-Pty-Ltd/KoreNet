"""
Tests for KoreNet sovereign engines:
- LICK Engine (all variants)
- UV Engine (full APO pipeline)
- Quantum Handshake Engine
- Parallel 40 Engine
- Redundancy Engine (Repeat 3)
- Sovereign Orchestrator
"""

import os
import time

import pytest

# ---------------------------------------------------------------------------
# LICK Engine
# ---------------------------------------------------------------------------


class TestLICKEngine:
    """Tests for the LICK signing engine with all variants."""

    def _make_engine(self):
        from korenet_infrastructure.engines.lick_engine import LICKEngine

        return LICKEngine(root_secret="test-lick-secret-key-256bit-long!")

    def test_all_variants_present(self):
        from korenet_infrastructure.engines.lick_engine import ALL_LICK_VARIANTS

        assert len(ALL_LICK_VARIANTS) >= 21

    def test_sign_and_validate_any(self):
        engine = self._make_engine()
        payload = {"kore_id": "K-001", "amount": 1000}
        sig = engine.sign(payload, "any")
        assert sig.signature
        assert sig.variant == "any"
        result = engine.validate(payload, sig.signature, sig.timestamp, "any")
        assert result.valid is True

    def test_sign_and_validate_all_variants(self):
        engine = self._make_engine()
        payload = {"test": "all_variants"}
        from korenet_infrastructure.engines.lick_engine import ALL_LICK_VARIANTS

        for variant in ALL_LICK_VARIANTS:
            sig = engine.sign(payload, variant.value)
            result = engine.validate(
                payload, sig.signature, sig.timestamp, variant.value
            )
            assert result.valid is True, f"Variant {variant.value} failed validation"

    def test_sign_all_variants_at_once(self):
        engine = self._make_engine()
        payload = {"multi": True}
        multi = engine.sign_all_variants(payload)
        assert multi.all_variants_signed is True
        assert multi.total_variants >= 21

    def test_validation_rejects_wrong_signature(self):
        engine = self._make_engine()
        payload = {"kore_id": "K-002"}
        sig = engine.sign(payload, "any")
        result = engine.validate(payload, "bad-signature", sig.timestamp, "any")
        assert result.valid is False

    def test_validation_rejects_expired_timestamp(self):
        engine = self._make_engine()
        payload = {"kore_id": "K-003"}
        old_ts = str(int(time.time()) - 600)
        sig = engine.sign(payload, "any", timestamp=old_ts)
        result = engine.validate(payload, sig.signature, old_ts, "any")
        assert result.valid is False
        assert "too old" in result.reason.lower() or "Timestamp" in result.reason

    def test_cross_variant_isolation(self):
        """A signature for one variant must NOT validate under another."""
        engine = self._make_engine()
        payload = {"isolation": True}
        sig = engine.sign(payload, "sovereign")
        result = engine.validate(payload, sig.signature, sig.timestamp, "military")
        assert result.valid is False

    def test_validate_any_variant(self):
        engine = self._make_engine()
        payload = {"find_me": True}
        sig = engine.sign(payload, "genesis")
        result = engine.validate_any_variant(payload, sig.signature, sig.timestamp)
        assert result.valid is True
        assert result.variant == "genesis"

    def test_generate_headers(self):
        engine = self._make_engine()
        headers = engine.generate_headers({"h": 1}, "universal")
        assert "x-lick-sig" in headers
        assert "x-lick-ts" in headers
        assert headers["x-lick-variant"] == "universal"

    def test_generate_all_variant_headers(self):
        engine = self._make_engine()
        headers = engine.generate_all_variant_headers({"h": 1})
        assert "x-lick-multi-sig" in headers
        assert "x-lick-variant-count" in headers

    def test_no_secret_raises(self, monkeypatch):
        from korenet_infrastructure.engines.lick_engine import LICKEngine

        # LICKEngine falls back to these env vars when root_secret is empty; the
        # test harness (conftest) supplies throwaway values, so isolate them here
        # to exercise the genuine "no secret configured" fail-closed path.
        monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
        monkeypatch.delenv("LICK_HMAC_SECRET", raising=False)

        engine = LICKEngine(root_secret="")
        with pytest.raises(ValueError, match="not configured"):
            engine.sign({"x": 1})

    def test_dashboard(self):
        engine = self._make_engine()
        engine.sign({"d": 1})
        d = engine.get_dashboard()
        assert d["total_variants"] >= 21
        assert d["no_stubs"] is True
        assert d["no_simulations"] is True
        assert d["no_fallbacks"] is True


# ---------------------------------------------------------------------------
# UV Engine
# ---------------------------------------------------------------------------


class TestUVEngine:
    """Tests for the UV (Universal Visibility) state engine."""

    def _make_engine(self):
        from korenet_infrastructure.engines.uv_engine import UVEngine

        return UVEngine()

    def test_register_asset(self):
        engine = self._make_engine()
        asset = engine.register_asset("A-001", bank_slug="fnb")
        assert asset.asset_id == "A-001"
        assert asset.state.value == "INVISIBLE"

    def test_full_apo_pipeline(self):
        engine = self._make_engine()
        engine.register_asset("A-002")
        transitions = engine.progress_to_spendable("A-002", "sovereign")
        assert len(transitions) == 4  # INVISIBLE→VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE
        asset = engine.get_asset("A-002")
        assert asset is not None
        assert asset.state.value == "SPENDABLE"

    def test_valid_transition(self):
        engine = self._make_engine()
        engine.register_asset("A-003")
        t = engine.transition("A-003", "VISIBLE")
        assert t.authorized is True
        assert t.to_state == "VISIBLE"

    def test_invalid_transition_raises(self):
        engine = self._make_engine()
        engine.register_asset("A-004")
        with pytest.raises(ValueError, match="Invalid UV transition"):
            engine.transition("A-004", "SPENDABLE")  # Can't skip states

    def test_mode_permission_rejection(self):
        engine = self._make_engine()
        engine.register_asset("A-005", mode="no-vision")
        with pytest.raises(PermissionError, match="cannot access"):
            engine.transition("A-005", "VISIBLE", "no-vision")

    def test_lock_and_settle(self):
        engine = self._make_engine()
        engine.register_asset("A-006")
        engine.progress_to_spendable("A-006", "sovereign")
        engine.lock_asset("A-006", "escrow hold")
        asset = engine.get_asset("A-006")
        assert asset is not None
        assert asset.state.value == "LOCKED"
        engine.settle_asset("A-006")
        asset = engine.get_asset("A-006")
        assert asset is not None
        assert asset.state.value == "SETTLED"

    def test_settled_is_terminal(self):
        engine = self._make_engine()
        engine.register_asset("A-007")
        engine.progress_to_spendable("A-007")
        engine.settle_asset("A-007")
        with pytest.raises(ValueError, match="Invalid UV transition"):
            engine.transition("A-007", "VISIBLE")

    def test_all_uv_modes_exist(self):
        from korenet_infrastructure.engines.uv_engine import ALL_UV_MODES

        assert len(ALL_UV_MODES) >= 11

    def test_dashboard(self):
        engine = self._make_engine()
        engine.register_asset("A-D1")
        d = engine.get_dashboard()
        assert d["total_assets"] == 1
        assert d["no_stubs"] is True


# ---------------------------------------------------------------------------
# Quantum Handshake Engine
# ---------------------------------------------------------------------------


class TestQuantumHandshakeEngine:
    """Tests for the Quantum Handshake engine."""

    def _make_engine(self):
        from korenet_infrastructure.engines.quantum_handshake_engine import (
            QuantumHandshakeEngine,
        )

        return QuantumHandshakeEngine()

    def test_single_handshake(self):
        engine = self._make_engine()
        result = engine.handshake("QH-LONDON-PRIMARY", "QH-NYC-SECONDARY")
        assert result.status.value == "VERIFIED"
        assert result.key_exchange_complete is True
        assert result.entanglement_verified is True

    def test_handshake_all_nodes(self):
        engine = self._make_engine()
        result = engine.handshake_all_nodes()
        assert result["total_handshakes"] == 45  # 10 choose 2
        assert result["all_verified"] is True

    def test_rekey_channel(self):
        engine = self._make_engine()
        engine.handshake("QH-LONDON-PRIMARY", "QH-TOKYO-TERTIARY")
        result = engine.rekey_channel("QH-LONDON-PRIMARY", "QH-TOKYO-TERTIARY")
        assert result.status.value == "VERIFIED"

    def test_mpc_sign(self):
        engine = self._make_engine()
        result = engine.mpc_sign({"tx": "settlement-001"})
        assert result["threshold_met"] is True
        assert result["shares_collected"] == 10
        assert result["signature"] != ""

    def test_mpc_threshold(self):
        engine = self._make_engine()
        result = engine.mpc_sign(
            {"tx": "settlement-002"},
            participating_nodes=["QH-LONDON-PRIMARY", "QH-NYC-SECONDARY"],
        )
        # Only 2 nodes < threshold of 7
        assert result["threshold_met"] is False

    def test_node_info(self):
        engine = self._make_engine()
        nodes = engine.get_node_info()
        assert len(nodes) == 10
        assert all(n["key_configured"] for n in nodes)

    def test_dashboard(self):
        engine = self._make_engine()
        d = engine.get_dashboard()
        assert d["total_nodes"] == 10
        assert d["no_stubs"] is True


# ---------------------------------------------------------------------------
# Parallel Engine
# ---------------------------------------------------------------------------


class TestParallelEngine:
    """Tests for the Parallel 40 execution engine."""

    def _make_engine(self):
        from korenet_infrastructure.engines.parallel_engine import ParallelEngine

        return ParallelEngine(tier="PARALLEL_40")

    def test_default_tier(self):
        engine = self._make_engine()
        d = engine.to_dict()
        assert d["tier"] == "PARALLEL_40"
        assert d["concurrency"] == 40

    def test_parallel_250_tier(self):
        from korenet_infrastructure.engines.parallel_engine import ParallelEngine

        engine = ParallelEngine(tier="PARALLEL_250", fail_fast=True)
        d = engine.to_dict()
        assert d["tier"] == "PARALLEL_250"
        assert d["concurrency"] == 250
        assert d["fail_fast"] is True

    def test_parallel_30_tier(self):
        from korenet_infrastructure.engines.parallel_engine import ParallelEngine

        engine = ParallelEngine(tier="PARALLEL_30", fail_fast=True)
        d = engine.to_dict()
        assert d["tier"] == "PARALLEL_30"
        assert d["concurrency"] == 30
        assert d["fail_fast"] is True

    def test_set_tier(self):
        engine = self._make_engine()
        result = engine.set_tier("PARALLEL_50")
        assert result["new_tier"] == "PARALLEL_50"
        assert engine.to_dict()["concurrency"] == 50

    def test_execute_batch(self):
        engine = self._make_engine()

        def sample_task(n: int) -> dict:
            return {"value": n * 2}

        tasks = [(f"task_{i}", sample_task, (i,), {}) for i in range(10)]
        batch = engine.execute_batch(tasks)
        assert batch.total_tasks == 10
        assert batch.completed == 10
        assert batch.failed == 0
        assert batch.all_succeeded is True

    def test_execute_functions(self):
        engine = self._make_engine()
        fns = [
            ("fn_a", lambda: {"result": "a"}),
            ("fn_b", lambda: {"result": "b"}),
        ]
        batch = engine.execute_functions(fns)
        assert batch.completed == 2
        assert batch.all_succeeded is True

    def test_map_parallel(self):
        engine = self._make_engine()
        batch = engine.map_parallel(
            lambda x: {"doubled": x * 2},
            [1, 2, 3, 4, 5],
            "double",
        )
        assert batch.completed == 5
        assert batch.all_succeeded is True

    def test_fail_fast(self):
        from korenet_infrastructure.engines.parallel_engine import ParallelEngine

        engine = ParallelEngine(tier="PARALLEL_10", fail_fast=True)

        def failing_task() -> dict:
            raise RuntimeError("boom")

        def ok_task() -> dict:
            return {"ok": True}

        tasks = [("fail", failing_task, (), {}), ("ok", ok_task, (), {})]
        batch = engine.execute_batch(tasks)
        assert batch.failed >= 1

    def test_dashboard(self):
        engine = self._make_engine()
        d = engine.get_dashboard()
        assert d["no_stubs"] is True
        assert "PARALLEL_30" in d["tiers_supported"]
        assert "PARALLEL_40" in d["tiers_supported"]


# ---------------------------------------------------------------------------
# Redundancy Engine
# ---------------------------------------------------------------------------


class TestRedundancyEngine:
    """Tests for the Triple Redundancy (Repeat 3) engine."""

    def _make_engine(self):
        from korenet_infrastructure.engines.redundancy_engine import RedundancyEngine

        return RedundancyEngine(mode="EXECUTE_ALL")

    def test_execute_all_consensus(self):
        engine = self._make_engine()

        def deterministic_op() -> dict:
            return {"status": "OK", "value": 42}

        result = engine.execute("test_op", deterministic_op)
        assert result.consensus_reached is True
        assert result.replicas_succeeded == 3
        assert result.final_result == {"status": "OK", "value": 42}

    def test_majority_consensus(self):
        engine = self._make_engine()
        call_count = 0

        def mostly_ok() -> dict:
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise RuntimeError("replica failure")
            return {"status": "OK"}

        result = engine.execute("majority_op", mostly_ok, mode="MAJORITY")
        assert result.consensus_reached is True
        assert result.replicas_succeeded == 2
        assert result.replicas_failed == 1

    def test_execute_all_no_consensus_on_failure(self):
        engine = self._make_engine()
        call_count = 0

        def unstable_op() -> dict:
            nonlocal call_count
            call_count += 1
            if call_count == 3:
                raise RuntimeError("third replica fails")
            return {"status": "OK"}

        result = engine.execute("unstable", unstable_op)
        # EXECUTE_ALL requires all 3 to succeed
        assert result.consensus_reached is False

    def test_failover_mode(self):
        engine = self._make_engine()

        def always_ok() -> dict:
            return {"status": "OK"}

        result = engine.execute_with_failover("failover_test", always_ok)
        assert result.consensus_reached is True
        # Primary succeeds, rest are skipped
        assert result.replicas_succeeded == 1

    def test_all_fail_no_consensus(self):
        engine = self._make_engine()

        def always_fail() -> dict:
            raise RuntimeError("fail")

        result = engine.execute("all_fail", always_fail)
        assert result.consensus_reached is False
        assert result.replicas_failed == 3

    def test_dashboard(self):
        engine = self._make_engine()
        d = engine.get_dashboard()
        assert d["redundancy_factor"] == 3
        assert d["no_stubs"] is True


# ---------------------------------------------------------------------------
# Sovereign Orchestrator
# ---------------------------------------------------------------------------


class TestSovereignOrchestrator:
    """Tests for the unified Sovereign Orchestrator."""

    def _make_orchestrator(self):
        from korenet_infrastructure.engines.sovereign_orchestrator import (
            SovereignOrchestrator,
        )

        return SovereignOrchestrator(lick_secret="test-lick-secret-key-256bit-long!")

    def test_sovereign_execute(self):
        orch = self._make_orchestrator()

        def settlement_fn() -> dict:
            return {"settled": True, "amount": 1_000_000}

        result = orch.sovereign_execute(
            "test_settlement",
            settlement_fn,
            payload={"kore_id": "K-001", "amount": 1_000_000},
        )
        assert result.lick_signed is True
        assert result.quantum_verified is True
        assert result.redundancy_consensus is True
        assert result.all_engines_ok is True

    def test_sovereign_execute_with_uv(self):
        orch = self._make_orchestrator()

        def transfer_fn() -> dict:
            return {"transferred": True}

        result = orch.sovereign_execute(
            "test_transfer",
            transfer_fn,
            payload={"kore_id": "K-002"},
            asset_id="ASSET-UV-001",
        )
        assert result.lick_signed is True
        assert result.uv_state == "SPENDABLE"

    def test_bootstrap_quantum_mesh(self):
        orch = self._make_orchestrator()
        result = orch.bootstrap_quantum_mesh()
        assert result["all_verified"] is True
        assert result["total_handshakes"] == 45

    def test_dashboard(self):
        orch = self._make_orchestrator()
        d = orch.get_dashboard()
        assert "lick" in d["engines"]
        assert "uv" in d["engines"]
        assert "quantum" in d["engines"]
        assert "parallel" in d["engines"]
        assert "redundancy" in d["engines"]
        assert d["no_stubs"] is True
        assert d["no_simulations"] is True
        assert d["no_fallbacks"] is True

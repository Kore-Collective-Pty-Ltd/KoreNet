"""Smoke tests covering stub-sweep round-2 rewritten orchestrators.

Every orchestrator rewritten on branch ``devin/1776846205-stub-sweep-round-2`` must:

* Fail-closed when ``LICK_HMAC_KEY`` is missing.
* Produce records with populated ``canonical_sha256`` + ``lick_signature_hex`` + ``evidence_path``.
* Persist atomic evidence packs under the configured evidence root.
* Produce byte-identical signatures when signed with the same key + payload.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    canonical_sha256,
    lick_sign,
)
from korenet_infrastructure.sovereign.gbcc_fully_armed_orchestrator import (
    GBCCFullyArmedOrchestrator,
)
from korenet_infrastructure.sovereign.global_ledger_repair_remediate_orchestrator import (
    GlobalLedgerRepairRemediateOrchestrator,
)
from korenet_infrastructure.sovereign.godmode_autonomous_orchestrator import (
    GodModeAutonomousOrchestrator,
)
from korenet_infrastructure.sovereign.hydration_orchestrator import (
    HydrationOrchestrator,
)
from korenet_infrastructure.sovereign.infinity_omega_orchestrator import (
    InfinityOmegaOrchestrator,
)
from korenet_infrastructure.sovereign.investec_node_vault_setup_orchestrator import (
    InvestecNodeVaultSetupOrchestrator,
)
from korenet_infrastructure.sovereign.ledger_finality_orchestrator import (
    LedgerFinalityOrchestrator,
)
from korenet_infrastructure.sovereign.master_orchestrator_production import (
    MasterOrchestratorProduction,
)
from korenet_infrastructure.sovereign.mesh_global_mesh_orchestrator import (
    MeshGlobalMeshOrchestrator,
)
from korenet_infrastructure.sovereign.nostro_orchestration_orchestrator import (
    NostroOrchestrationOrchestrator,
)
from korenet_infrastructure.sovereign.production_activation_launcher import (
    ProductionActivationLauncher,
)
from korenet_infrastructure.sovereign.quantum_sovereign_launcher import (
    QuantumSovereignLauncher,
)
from korenet_infrastructure.sovereign.sync_rails_uetr_uv_orchestrator import (
    SyncRailsUETRUVOrchestrator,
)

HEX_KEY = "0x" + "ab" * 32


@pytest.fixture
def evidence_root(tmp_path: Path) -> Path:
    return tmp_path / "evidence"


def _assert_sealed(rec_dict: dict, evidence_root: Path) -> None:
    assert rec_dict["canonical_sha256"] and len(rec_dict["canonical_sha256"]) == 64
    assert rec_dict["lick_signature_hex"] and len(rec_dict["lick_signature_hex"]) == 64
    p = Path(rec_dict["evidence_path"])
    assert p.exists() and p.is_file()
    # Pack must be inside the provided evidence_root
    assert evidence_root in p.parents
    envelope = json.loads(p.read_text())
    assert envelope["canonical_sha256"] == rec_dict["canonical_sha256"]
    assert envelope["lick_signature_hex"] == rec_dict["lick_signature_hex"]


class TestFailClosedMissingKey:
    """Every rewritten orchestrator must raise when LICK_HMAC_KEY is missing."""

    @pytest.mark.parametrize(
        "cls",
        [
            MasterOrchestratorProduction,
            GodModeAutonomousOrchestrator,
            QuantumSovereignLauncher,
            InfinityOmegaOrchestrator,
            GBCCFullyArmedOrchestrator,
            ProductionActivationLauncher,
            InvestecNodeVaultSetupOrchestrator,
            MeshGlobalMeshOrchestrator,
            NostroOrchestrationOrchestrator,
            GlobalLedgerRepairRemediateOrchestrator,
            HydrationOrchestrator,
            SyncRailsUETRUVOrchestrator,
            LedgerFinalityOrchestrator,
        ],
    )
    def test_fail_closed(self, cls) -> None:
        with pytest.raises(SovereignEvidenceError):
            cls(env={})


class TestGodmode:
    def test_register_sub_orchestrator(self, evidence_root: Path) -> None:
        orch = GodModeAutonomousOrchestrator(
            hmac_key=HEX_KEY, evidence_root=evidence_root
        )
        rec = orch.register_sub_orchestrator("master", {"phase": "BOOT"})
        _assert_sealed(rec.__dict__, evidence_root)


class TestQuantum:
    def test_handshake(self, evidence_root: Path) -> None:
        orch = QuantumSovereignLauncher(hmac_key=HEX_KEY, evidence_root=evidence_root)
        rec = orch.perform_quantum_handshake("NODE-A")
        _assert_sealed(rec.__dict__, evidence_root)


class TestInfinity:
    def test_allocate(self, evidence_root: Path) -> None:
        orch = InfinityOmegaOrchestrator(hmac_key=HEX_KEY, evidence_root=evidence_root)
        rec = orch.allocate_infinity_fund("TREASURY", 1_000_000_000, "seed")
        _assert_sealed(rec.__dict__, evidence_root)

    def test_settle_rejects_zero(self, evidence_root: Path) -> None:
        orch = InfinityOmegaOrchestrator(hmac_key=HEX_KEY, evidence_root=evidence_root)
        with pytest.raises(SovereignEvidenceError):
            orch.settle_omega("CORR", "AAAA", "BBBB", 0, "uetr-1")


class TestGbcc:
    def test_arm_bank_matrix(self, evidence_root: Path) -> None:
        orch = GBCCFullyArmedOrchestrator(hmac_key=HEX_KEY, evidence_root=evidence_root)
        result = orch.arm_bank_matrix()
        _assert_sealed(result.__dict__, evidence_root)


class TestProductionActivation:
    def test_activate_product(self, evidence_root: Path) -> None:
        orch = ProductionActivationLauncher(
            hmac_key=HEX_KEY, evidence_root=evidence_root
        )
        rec = orch.activate_product("AFRI")
        _assert_sealed(rec.__dict__, evidence_root)


class TestInvestec:
    def test_setup_vault(self, evidence_root: Path) -> None:
        orch = InvestecNodeVaultSetupOrchestrator(
            hmac_key=HEX_KEY, evidence_root=evidence_root
        )
        rec = orch.setup_vault()
        _assert_sealed(rec.__dict__, evidence_root)


class TestMesh:
    def test_link_requires_registered_nodes(self, evidence_root: Path) -> None:
        orch = MeshGlobalMeshOrchestrator(hmac_key=HEX_KEY, evidence_root=evidence_root)
        with pytest.raises(SovereignEvidenceError):
            orch.add_link("A", "B", 1000)

    def test_full_link(self, evidence_root: Path) -> None:
        orch = MeshGlobalMeshOrchestrator(hmac_key=HEX_KEY, evidence_root=evidence_root)
        orch.register_node("A", "za", "AAAAZAJJ", "treasury")
        orch.register_node("B", "us", "BBBBUS33", "treasury")
        rec = orch.add_link("A", "B", 10_000)
        _assert_sealed(rec.__dict__, evidence_root)


class TestNostro:
    def test_reconcile_agreed(self, evidence_root: Path) -> None:
        orch = NostroOrchestrationOrchestrator(
            hmac_key=HEX_KEY, evidence_root=evidence_root
        )
        n = orch.register_nostro("AAAAAA", "BBBBBB", "USD", 100)
        v = orch.register_vostro("BBBBBB", "AAAAAA", "USD", 100)
        rec = orch.reconcile_pair(n.nostro_id, v.vostro_id)
        _assert_sealed(rec.__dict__, evidence_root)
        assert rec.status == "AGREED"


class TestRepair:
    def test_repair_and_certificate(self, evidence_root: Path) -> None:
        orch = GlobalLedgerRepairRemediateOrchestrator(
            hmac_key=HEX_KEY, evidence_root=evidence_root
        )
        orch.repair("ledger-1", "REPAIR", "stale row")
        orch.purge_artifact("orphan_posting", "POST-1")
        cert = orch.issue_certificate()
        _assert_sealed(cert.__dict__, evidence_root)
        assert cert.action_count == 1
        assert cert.purge_count == 1


class TestHydration:
    def test_hydrate(self, evidence_root: Path) -> None:
        orch = HydrationOrchestrator(hmac_key=HEX_KEY, evidence_root=evidence_root)
        v = orch.hydrate_vault("v1", 1000)
        p = orch.hydrate_pool("p1", "za", 500)
        _assert_sealed(v.__dict__, evidence_root)
        _assert_sealed(p.__dict__, evidence_root)
        c = orch.attest_composite()
        _assert_sealed(c, evidence_root)
        assert c["total_vault_usd6"] == 1000
        assert c["total_pool_usd6"] == 500


class TestSyncRails:
    def test_uv_validates(self, evidence_root: Path) -> None:
        orch = SyncRailsUETRUVOrchestrator(
            hmac_key=HEX_KEY, evidence_root=evidence_root
        )
        with pytest.raises(SovereignEvidenceError):
            orch.sync_uv("uv-1", "BOGUS")
        rec = orch.sync_uv("uv-1", "VISIBLE")
        _assert_sealed(rec.__dict__, evidence_root)

    def test_heartbeat_increments(self, evidence_root: Path) -> None:
        orch = SyncRailsUETRUVOrchestrator(
            hmac_key=HEX_KEY, evidence_root=evidence_root
        )
        hb1 = orch.heartbeat()
        hb2 = orch.heartbeat()
        assert hb2.tick == hb1.tick + 1


class TestFinality:
    def test_check_and_seal(self, evidence_root: Path) -> None:
        orch = LedgerFinalityOrchestrator(hmac_key=HEX_KEY, evidence_root=evidence_root)
        c = orch.check_finality("ledger-1", "post-1", "POSTED", "VERIFIED")
        assert c.is_final is True
        s = orch.seal_ledger("ledger-1", 0, 1)
        _assert_sealed(s.__dict__, evidence_root)
        cert = orch.issue_epoch_certificate(0)
        assert cert.seal_count == 1


class TestSignatureDeterminism:
    """Same key + same payload must produce identical canonical sha + LICK signature."""

    def test_deterministic(self) -> None:
        from korenet_infrastructure.sovereign._evidence import resolve_lick_hmac_key

        key = resolve_lick_hmac_key(HEX_KEY)
        payload = {"b": 2, "a": 1, "list": [3, 1, 2]}
        sha1 = canonical_sha256(payload)
        sha2 = canonical_sha256(payload)
        assert sha1 == sha2
        sig1 = lick_sign(key, sha1, payload)
        sig2 = lick_sign(key, sha2, payload)
        assert sig1 == sig2

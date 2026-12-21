"""Tests for :mod:`korenet_infrastructure.sovereign.investec_cov_29b_orchestrator`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import pytest

from korenet_infrastructure.sovereign.investec_cov_29b_orchestrator import (
    COV29B_AMOUNT_ZAR,
    COV29B_CURRENCY,
    INVESTEC_BIC,
    INVESTEC_NOSTRO,
    STANDARD_BANK_BIC,
    InvestecCov29BError,
    InvestecCov29BOrchestrator,
)

CUSTOMER_UETR = "a9a16f40-fb5c-4b89-9b4a-4dd40935d7aa"


def _valid_env(tmp: Path) -> Dict[str, str]:
    return {
        "LICK_HMAC_KEY": "0x" + "cd" * 32,
        "KORENET_SOVEREIGN_AUTHORITY": "ASSERTED",
        "KORENET_GODMODE_TOGGLE": "ON",
        "KORENET_MTLS_CLIENT_FINGERPRINT": "b" * 64,
        "KORENET_MTLS_ALLOWED_FINGERPRINTS": "b" * 64,
        "KORENET_JWT_SUPERADMIN_SUBJECT": "bryan@korenet.cloud",
        "KORENET_JWT_SUPERADMIN_ALLOWLIST": "bryan@korenet.cloud",
        "KORENET_QUANTUM_HANDSHAKE_NONCE": "n" * 32,
        "KORENET_SOVEREIGN_EVIDENCE_DIR": str(tmp),
    }


def test_default_run_goes_to_outbox_pending_human_gate(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    o = InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)
    r = o.run()
    assert r.transmission_mode == "OUTBOX_LICK_SIGNED"
    assert r.transmission_status == "AWAITING_HUMAN_GATE"
    assert r.outbox_path is not None
    assert Path(r.outbox_path).exists()
    assert Path(r.evidence_path).exists()


def test_mt202_cov_carries_canonical_routing(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    o = InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)
    r = o.run()
    assert r.amount == COV29B_AMOUNT_ZAR
    assert r.currency == COV29B_CURRENCY
    assert r.ordering_institution_bic == STANDARD_BANK_BIC
    assert r.beneficiary_institution_bic == INVESTEC_BIC
    assert r.nostro_account == INVESTEC_NOSTRO
    assert INVESTEC_NOSTRO in r.mt202_cov_content
    assert INVESTEC_BIC in r.mt202_cov_content
    assert "ZAR29000000000,00" in r.mt202_cov_content
    # UETR parity — same UETR on both legs (SWIFT rule).
    assert r.uetr == CUSTOMER_UETR
    assert r.uetr in r.mt202_cov_content
    assert r.uetr in r.pacs009_cov_content


def test_missing_gateway_falls_back_to_outbox_on_execute(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env["KORENET_COV29B_EXECUTE"] = "TRUE"
    o = InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)
    r = o.run()
    # No gateway creds configured → outbox with AWAITING_GATEWAY_CREDS status.
    assert r.transmission_mode == "OUTBOX_LICK_SIGNED"
    assert r.transmission_status == "AWAITING_GATEWAY_CREDS"


def test_live_transmit_via_injected_transmitter(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env["KORENET_COV29B_EXECUTE"] = "TRUE"
    env["KORE_SWIFT_GATEWAY_HOST"] = "gateway.example.com"
    env["KORE_SWIFT_GATEWAY_CERT"] = "/etc/ssl/cert.pem"
    env["KORE_SWIFT_GATEWAY_KEY"] = "/etc/ssl/key.pem"
    env["KORE_SWIFT_GATEWAY_CA"] = "/etc/ssl/ca.pem"

    class _FakeTransmitter:
        def __init__(self) -> None:
            self.fins = []
            self.mxs = []

        def transmit_fin(self, msg):
            self.fins.append(msg)
            return True

        def transmit_mx(self, msg):
            self.mxs.append(msg)
            return True

    transmitter = _FakeTransmitter()
    o = InvestecCov29BOrchestrator(
        env=env, customer_uetr=CUSTOMER_UETR, swift_alliance_transmitter=transmitter
    )
    r = o.run()
    assert r.transmission_mode == "SWIFT_ALLIANCE_ACCESS"
    assert r.transmission_status == "TRANSMITTED"
    assert r.outbox_path is None
    assert len(transmitter.fins) == 1
    assert len(transmitter.mxs) == 1


def test_logic_app_rail_missing_url_falls_back_to_outbox(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env["KORENET_COV29B_EXECUTE"] = "TRUE"
    env["KORENET_COV29B_RAIL"] = "LOGIC_APP"
    o = InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)
    r = o.run()
    assert r.transmission_mode == "OUTBOX_LICK_SIGNED"
    assert r.transmission_status == "AWAITING_LOGIC_APP_URL"
    assert r.outbox_path is not None
    assert Path(r.outbox_path).exists()


def test_logic_app_rail_live_dispatch_via_injected_transmitter(
    tmp_path: Path,
) -> None:
    from korenet_infrastructure.sovereign.logic_app_mt202cov_transmitter import (
        LogicAppTransmissionResult,
    )

    env = _valid_env(tmp_path)
    env["KORENET_COV29B_EXECUTE"] = "TRUE"
    env["KORENET_COV29B_RAIL"] = "LOGIC_APP"
    env["KORENET_COV29B_LOGICAPP_URL"] = (
        "https://korenet-cov29b.logic.azure.com/workflows/abc/triggers/manual/run?sv=1"
    )

    dispatched = []

    class _FakeLogicAppTransmitter:
        def dispatch(
            self,
            *,
            leg,
            message,
            uetr,
            envelope,
            canonical_sha256,
            lick_signature_hex,
        ):
            dispatched.append(
                {
                    "leg": leg,
                    "uetr": uetr,
                    "envelope": envelope,
                    "canonical_sha256": canonical_sha256,
                    "lick_signature_hex": lick_signature_hex,
                }
            )
            return LogicAppTransmissionResult(
                ok=True,
                http_status=200,
                bank_reference=f"LOGICAPP-{leg}-REF",
                gateway_detail="accepted",
            )

    transmitter = _FakeLogicAppTransmitter()
    o = InvestecCov29BOrchestrator(
        env=env, customer_uetr=CUSTOMER_UETR, logic_app_transmitter=transmitter
    )
    r = o.run()
    assert r.transmission_mode == "LOGIC_APP_HTTPS"
    assert r.transmission_status == "TRANSMITTED"
    assert r.outbox_path is None
    assert [d["leg"] for d in dispatched] == ["FIN", "MX"]
    # UETR parity across both legs in the dispatched envelopes.
    assert {d["uetr"] for d in dispatched} == {r.uetr}
    # Envelope carries the cover-leg routing + LICK signature per leg.
    for d in dispatched:
        env_body = d["envelope"]
        assert env_body["ordering_institution_bic"] == STANDARD_BANK_BIC
        assert env_body["beneficiary_institution_bic"] == INVESTEC_BIC
        assert env_body["nostro_account"] == INVESTEC_NOSTRO
        assert env_body["uetr"] == r.uetr
        assert len(d["canonical_sha256"]) == 64
        assert len(d["lick_signature_hex"]) == 64


def test_logic_app_rail_rejected_fin_writes_failed_outbox(tmp_path: Path) -> None:
    from korenet_infrastructure.sovereign.logic_app_mt202cov_transmitter import (
        LogicAppTransmissionResult,
    )

    env = _valid_env(tmp_path)
    env["KORENET_COV29B_EXECUTE"] = "TRUE"
    env["KORENET_COV29B_RAIL"] = "LOGIC_APP"
    env["KORENET_COV29B_LOGICAPP_URL"] = (
        "https://korenet-cov29b.logic.azure.com/workflows/abc/triggers/manual/run?sv=1"
    )

    class _RejectingTransmitter:
        def dispatch(self, **_kwargs):
            return LogicAppTransmissionResult(
                ok=False,
                http_status=502,
                bank_reference="",
                gateway_detail="upstream SAA unavailable",
            )

    o = InvestecCov29BOrchestrator(
        env=env,
        customer_uetr=CUSTOMER_UETR,
        logic_app_transmitter=_RejectingTransmitter(),
    )
    r = o.run()
    assert r.transmission_mode == "OUTBOX_LICK_SIGNED"
    assert r.transmission_status == "FAILED"
    assert r.outbox_path is not None
    assert "upstream SAA unavailable" in r.transmission_detail


def test_logic_app_rail_partial_transmit_mx_rejected(tmp_path: Path) -> None:
    from korenet_infrastructure.sovereign.logic_app_mt202cov_transmitter import (
        LogicAppTransmissionResult,
    )

    env = _valid_env(tmp_path)
    env["KORENET_COV29B_EXECUTE"] = "TRUE"
    env["KORENET_COV29B_RAIL"] = "LOGIC_APP"
    env["KORENET_COV29B_LOGICAPP_URL"] = (
        "https://korenet-cov29b.logic.azure.com/workflows/abc/triggers/manual/run?sv=1"
    )

    class _FinOkMxRejectTransmitter:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def dispatch(self, *, leg, **_kwargs):
            self.calls.append(leg)
            if leg == "FIN":
                return LogicAppTransmissionResult(
                    ok=True,
                    http_status=200,
                    bank_reference="LOGICAPP-FIN-REF",
                    gateway_detail="accepted",
                )
            return LogicAppTransmissionResult(
                ok=False,
                http_status=422,
                bank_reference="",
                gateway_detail="BAH envelope rejected",
            )

    t = _FinOkMxRejectTransmitter()
    o = InvestecCov29BOrchestrator(
        env=env, customer_uetr=CUSTOMER_UETR, logic_app_transmitter=t
    )
    r = o.run()
    assert r.transmission_mode == "OUTBOX_LICK_SIGNED"
    assert r.transmission_status == "PARTIAL_TRANSMIT"
    assert r.outbox_path is not None
    assert (
        "PARTIAL_TRANSMIT_FIN_SENT_MX_REJECTED" not in r.transmission_detail
    )  # status encoded in pack, not detail
    assert "BAH envelope rejected" in r.transmission_detail
    assert t.calls == ["FIN", "MX"]


def test_unknown_rail_fails_closed(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env["KORENET_COV29B_EXECUTE"] = "TRUE"
    env["KORENET_COV29B_RAIL"] = "CARRIER_PIGEON"
    o = InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)
    with pytest.raises(InvestecCov29BError):
        o.run()


def test_invalid_amount_fails_closed(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    with pytest.raises(InvestecCov29BError):
        InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR, amount=0.0)
    with pytest.raises(InvestecCov29BError):
        InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR, amount=-1.0)


def test_wrong_currency_fails_closed(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    with pytest.raises(InvestecCov29BError):
        InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR, currency="USD")


def test_missing_lick_key_fails_closed(tmp_path: Path) -> None:
    from korenet_infrastructure.sovereign._evidence import SovereignEvidenceError

    env = _valid_env(tmp_path)
    env.pop("LICK_HMAC_KEY")
    with pytest.raises((InvestecCov29BError, SovereignEvidenceError)):
        InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)


def test_missing_authority_leg_fails_closed(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env.pop("KORENET_QUANTUM_HANDSHAKE_NONCE")
    o = InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)
    with pytest.raises(Exception):
        o.run()


def test_evidence_pack_is_lick_signed(tmp_path: Path) -> None:
    import hashlib
    import hmac

    env = _valid_env(tmp_path)
    o = InvestecCov29BOrchestrator(env=env, customer_uetr=CUSTOMER_UETR)
    r = o.run()

    envelope = json.loads(Path(r.evidence_path).read_text())
    assert envelope["canonical_sha256"] == r.evidence_sha256
    assert envelope["lick_signature_hex"] == r.evidence_signature_hex
    # Signature must verify under the LICK HMAC key.
    key = bytes.fromhex("cd" * 32)
    hashed = {
        "canonical_sha256": envelope["canonical_sha256"],
        "payload": envelope["evidence"],
    }
    canonical = json.dumps(
        hashed, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")
    expected = hmac.new(key, canonical, hashlib.sha256).hexdigest()
    assert expected == r.evidence_signature_hex


@pytest.mark.parametrize("customer_uetr", [None, "", "not-a-uetr"])
def test_missing_or_invalid_customer_uetr_fails_closed(tmp_path, customer_uetr):
    with pytest.raises(ValueError):
        InvestecCov29BOrchestrator(
            env=_valid_env(tmp_path), customer_uetr=customer_uetr
        )

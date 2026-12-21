"""ACEUDO / Global Africa Bank GFS API v1 H2H client.

No network: every HTTP call goes to a fake session.
"""

from __future__ import annotations

import json

import pytest
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from korenet_infrastructure.banking_rails import aceudo_gab_h2h as gab
from korenet_infrastructure.banking_rails.aceudo_gab_h2h import (
    GAB_RUNBOOK_CONFIRMATION_PHRASES,
    GAB_TEST_RUNBOOK_ID,
    AceudoGabH2HClient,
    AceudoGabH2HConfig,
    GabAmbiguousSubmission,
    GabAuthenticationRejected,
    GabConfigurationError,
    GabGatewayUnavailable,
    GabIdempotencyConflict,
    GabSubmissionAuthorization,
    GabTransmissionBlocked,
    GabValidationError,
    GfsInstruction,
    SettlementEvidence,
    derive_key_id,
    gfs1_signing_base,
    sign_gfs1,
    verify_gfs1,
)

PRIVATE_KEY = Ed25519PrivateKey.generate()
PRIVATE_PEM = PRIVATE_KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
KEY_ID = derive_key_id(PRIVATE_KEY.public_key())
CREDENTIAL = "A" * 21 + "_test-credential-" + "z" * 5
SENDER = "KORE-COLLECTIVE-PTY-LTD"
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


@pytest.fixture(autouse=True)
def _capture_events(monkeypatch):
    events = []
    monkeypatch.setattr(
        gab, "_publish", lambda topic, payload: events.append((topic, payload))
    )
    return events


class FakeResponse:
    def __init__(self, status_code, body=None, text=None, headers=None):
        self.status_code = status_code
        if text is not None:
            self.content = text.encode()
        elif body is None:
            self.content = b""
        else:
            self.content = json.dumps(body).encode()
        self.headers = headers or {}


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.trust_env = True

    def request(self, method, url, headers=None, data=None, **kwargs):
        self.calls.append(
            {"method": method, "url": url, "headers": headers, "data": data, **kwargs}
        )
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)


def _config(**overrides):
    base = dict(
        base_url="https://h2h.aceudo.co.za",
        sender_id=SENDER,
        key_id=KEY_ID,
        signing_key_pem=PRIVATE_PEM,
        api_credential=CREDENTIAL,
        enabled=True,
        max_read_attempts=3,
    )
    base.update(overrides)
    return AceudoGabH2HConfig(**base)


def _instruction(**overrides):
    base = dict(
        instruction_id="KNT-GAB-TEST-0001",
        currency="ZAR",
        amount="1.00",
        beneficiary_name="Agreed Test Beneficiary",
        beneficiary_account="1234 5678 9012",
        beneficiary_bank="Agreed Test Bank",
        reference="GAB-INTEG-TEST-01",
    )
    base.update(overrides)
    return GfsInstruction(**base)


def _authorization(client, instruction, **overrides):
    _, fp = client.build_instruction_payload(instruction)
    base = dict(
        runbook_id=GAB_TEST_RUNBOOK_ID,
        confirmation_phrase=GAB_RUNBOOK_CONFIRMATION_PHRASES[GAB_TEST_RUNBOOK_ID],
        approval_envelope_id="env-0001",
        payload_fingerprint=fp,
        maker="maker@korenet.cloud",
        checker="checker@korenet.cloud",
        pnr_armed=True,
        kill_switch_clear=True,
    )
    base.update(overrides)
    return GabSubmissionAuthorization(**base)


def _client(responses, **config_overrides):
    session = FakeSession(responses)
    client = AceudoGabH2HClient(
        _config(**config_overrides), session=session, sleep=lambda s: None
    )
    return client, session


# -- configuration ---------------------------------------------------------


def test_default_base_url_is_published_hostname(monkeypatch):
    monkeypatch.delenv("ACEUDO_GAB_H2H_BASE_URL", raising=False)
    assert AceudoGabH2HConfig.from_env().base_url == "https://h2h.aceudo.co.za"


@pytest.mark.parametrize(
    "url",
    [
        "https://102.209.13.81",
        "https://104.16.1.1",
        "http://h2h.aceudo.co.za",
        "https://h2h.aceudo.co.za:8443",
        "https://h2h.aceudo.co.za/api",
    ],
)
def test_endpoint_rules_reject_ip_plaintext_and_wrong_port(url):
    with pytest.raises(GabConfigurationError):
        _config(base_url=url).validate_endpoint()


def test_unprovisioned_sender_fails_closed_before_network():
    client, session = _client([], api_credential="", key_id="")
    with pytest.raises(GabConfigurationError, match="ACEUDO_GAB_H2H_KEY_ID"):
        client.get_instruction_status("KNT-GAB-TEST-0001")
    assert session.calls == []


def test_redacted_config_has_no_secrets():
    redacted = json.dumps(_config().redacted())
    assert CREDENTIAL not in redacted
    assert "PRIVATE KEY" not in redacted


@pytest.mark.parametrize(
    "overrides, match",
    [
        ({"api_credential": "too-short"}, "GFS credential"),
        ({"sender_id": "KORE COLLECTIVE"}, "SENDER_ID"),
        ({"key_id": "korenet-gab-0011223344556677"}, "does not match"),
    ],
)
def test_bad_sender_material_fails_closed_before_network(overrides, match):
    client, session = _client([], **overrides)
    with pytest.raises(GabConfigurationError, match=match):
        client.get_instruction_status("KNT-GAB-TEST-0001")
    assert session.calls == []


# -- signing ---------------------------------------------------------------


def test_gfs1_signing_base_matches_gab_contract():
    base = gfs1_signing_base(
        "GET",
        "/api/v1/fiat/instructions/connectivity-check",
        "1730000000",
        "synthetic_nonce_12345678",
        "",
        b"",
    )
    assert base.decode() == "\n".join(
        [
            "GFS1",
            "GET",
            "/api/v1/fiat/instructions/connectivity-check",
            "1730000000",
            "synthetic_nonce_12345678",
            "",
            EMPTY_SHA256,
        ]
    )
    assert not base.endswith(b"\n")


@pytest.mark.parametrize(
    "timestamp, nonce, path",
    [
        ("173000000", "synthetic_nonce_12345678", "/api"),
        ("1730000000", "short", "/api"),
        ("1730000000", "has space nonce 1234", "/api"),
        ("1730000000", "synthetic_nonce_12345678", "/api?x=1"),
    ],
)
def test_gfs1_signing_base_rejects_malformed_inputs(timestamp, nonce, path):
    with pytest.raises(GabValidationError):
        gfs1_signing_base("GET", path, timestamp, nonce, "", b"")


def test_read_request_is_gfs1_signed_and_verifiable():
    client, session = _client(
        [
            FakeResponse(
                200, {"status": "ACCEPTED"}, headers={"X-Correlation-ID": "GFC-1"}
            )
        ]
    )
    response = client.get_instruction_status(
        "KNT-GAB-TEST-0001", correlation_id="corr-1"
    )
    call = session.calls[0]
    path = "/api/v1/fiat/instructions/KNT-GAB-TEST-0001"
    assert call["url"] == "https://h2h.aceudo.co.za" + path
    assert call["verify"] is True and call["allow_redirects"] is False
    headers = call["headers"]
    assert headers["Authorization"] == f"GFS {SENDER}.{CREDENTIAL}"
    assert len(headers["X-GFS-Timestamp"]) == 10
    assert "Idempotency-Key" not in headers
    assert "Signature-Input" not in headers and "Content-Digest" not in headers
    assert verify_gfs1("GET", path, headers, None, PRIVATE_KEY.public_key())
    assert not verify_gfs1("GET", path + "X", headers, None, PRIVATE_KEY.public_key())
    assert response.body == {"status": "ACCEPTED"}
    assert response.correlation_id == "corr-1"
    assert response.gab_correlation_id == "GFC-1"


def test_tampered_body_fails_verification():
    client, session = _client([FakeResponse(202, {"status": "RECEIVED"})])
    instruction = _instruction()
    client.submit_instruction(instruction, _authorization(client, instruction))
    call = session.calls[0]
    headers = call["headers"]
    pub = PRIVATE_KEY.public_key()
    path = "/api/v1/fiat/instructions"
    assert headers["Idempotency-Key"]
    assert verify_gfs1("POST", path, headers, call["data"], pub)
    tampered = call["data"].replace(b'"1.00"', b'"1000000.00"')
    assert not verify_gfs1("POST", path, headers, tampered, pub)
    no_idem = {k: v for k, v in headers.items() if k != "Idempotency-Key"}
    assert not verify_gfs1("POST", path, no_idem, call["data"], pub)


def test_each_signature_uses_a_fresh_nonce():
    a = sign_gfs1("GET", "/x", None, PRIVATE_KEY, SENDER, CREDENTIAL)
    b = sign_gfs1("GET", "/x", None, PRIVATE_KEY, SENDER, CREDENTIAL)
    assert a["X-GFS-Nonce"] != b["X-GFS-Nonce"]


def test_every_endpoint_path_matches_spec():
    client, session = _client([FakeResponse(200, {"status": "X"}) for _ in range(4)])
    client.get_instruction_status("ID-1")
    client.get_settlement_status("ID-1")
    client.get_transaction_status("ID-1")
    client.get_reconciliation("ID-1")
    assert [c["url"].split(".co.za")[1] for c in session.calls] == [
        "/api/v1/fiat/instructions/ID-1",
        "/api/v1/fiat/settlements/ID-1",
        "/api/v1/fiat/transactions/ID-1",
        "/api/v1/reconciliation/ID-1",
    ]


def test_instruction_id_cannot_traverse_paths():
    client, session = _client([])
    with pytest.raises(GabValidationError):
        client.get_reconciliation("../admin")
    assert session.calls == []


# -- error mapping ---------------------------------------------------------


def test_401_maps_to_auth_rejected_and_routes_error(_capture_events):
    client, _ = _client(
        [
            FakeResponse(
                401,
                {"error": {"code": "GFS_AUTHENTICATION_FAILED", "message": "x"}},
                headers={"X-Correlation-ID": "GFC-9"},
            )
        ]
    )
    with pytest.raises(
        GabAuthenticationRejected, match="GFS_AUTHENTICATION_FAILED"
    ) as e:
        client.get_reconciliation("ID-1")
    assert e.value.gab_correlation_id == "GFC-9"
    assert any(
        t == "korenet-payment-errors" and p["eventType"] == "GabH2HCallFailed"
        for t, p in _capture_events
    )


def test_cloudflare_tunnel_down_is_retried_then_reported():
    client, session = _client([FakeResponse(530, text="error code: 1033")] * 3)
    with pytest.raises(GabGatewayUnavailable, match="tunnel"):
        client.get_settlement_status("ID-1")
    assert len(session.calls) == 3


def test_read_recovers_after_transient_failure():
    client, session = _client(
        [
            requests.exceptions.ConnectionError("reset"),
            FakeResponse(200, {"status": "OK"}),
        ]
    )
    assert client.get_transaction_status("ID-1").body == {"status": "OK"}
    assert len(session.calls) == 2
    assert (
        session.calls[0]["headers"]["X-GFS-Nonce"]
        != session.calls[1]["headers"]["X-GFS-Nonce"]
    )


# -- submission gate -------------------------------------------------------


def test_submit_blocked_when_disabled():
    client, session = _client([], enabled=False)
    instruction = _instruction()
    with pytest.raises(GabTransmissionBlocked, match="ENABLED is off"):
        client.submit_instruction(instruction, _authorization(client, instruction))
    assert session.calls == []


def test_submit_blocked_without_authorization(_capture_events):
    client, session = _client([])
    with pytest.raises(GabTransmissionBlocked):
        client.submit_instruction(_instruction(), None)
    assert session.calls == []
    assert any(
        p["eventType"] == "GabH2HTransmissionBlocked" for _, p in _capture_events
    )


@pytest.mark.parametrize(
    "override, reason",
    [
        ({"confirmation_phrase": "yes"}, "confirmation phrase"),
        ({"checker": "MAKER@korenet.cloud"}, "different people"),
        ({"pnr_armed": False}, "PNR"),
        ({"kill_switch_clear": False}, "kill-switch"),
        ({"runbook_id": "RB-OTHER"}, "not a GAB submit runbook"),
        ({"approval_envelope_id": ""}, "envelope"),
    ],
)
def test_submit_blocked_on_each_gate(override, reason):
    client, session = _client([])
    instruction = _instruction()
    with pytest.raises(GabTransmissionBlocked, match=reason):
        client.submit_instruction(
            instruction, _authorization(client, instruction, **override)
        )
    assert session.calls == []


def test_approval_cannot_be_reused_for_a_larger_amount():
    client, session = _client([])
    approved = _instruction(amount="1.00")
    authorization = _authorization(client, approved)
    with pytest.raises(GabTransmissionBlocked, match="different payload"):
        client.submit_instruction(_instruction(amount="1000.00"), authorization)
    assert session.calls == []


def test_successful_submit_is_idempotent_and_never_claims_funds(_capture_events):
    client, session = _client([FakeResponse(202, {"status": "ACCEPTED"})])
    instruction = _instruction()
    response = client.submit_instruction(
        instruction, _authorization(client, instruction)
    )
    assert response.status_code == 202
    call = session.calls[0]
    assert call["headers"]["Idempotency-Key"] == "instr-KNT-GAB-TEST-0001"
    sent = json.loads(call["data"])
    assert sent["amount"] == "1.00" and sent["beneficiary"]["account"] == "123456789012"
    accepted = [
        p for _, p in _capture_events if p["eventType"] == "GabInstructionAccepted"
    ][0]
    assert accepted["fundsReceiptConfirmed"] is False
    assert "123456789012" not in json.dumps(accepted)


def test_resubmitting_same_id_with_different_material_is_refused():
    client, _ = _client([FakeResponse(202, {"status": "ACCEPTED"})])
    first = _instruction()
    client.submit_instruction(first, _authorization(client, first))
    second = _instruction(reference="DIFFERENT-REF")
    with pytest.raises(GabIdempotencyConflict):
        client.submit_instruction(second, _authorization(client, second))


def test_submit_timeout_is_ambiguous_and_not_retried():
    client, session = _client([requests.exceptions.ReadTimeout("slow")])
    instruction = _instruction()
    with pytest.raises(GabAmbiguousSubmission):
        client.submit_instruction(instruction, _authorization(client, instruction))
    assert len(session.calls) == 1


def test_submit_5xx_is_ambiguous():
    client, session = _client([FakeResponse(502, {"error": "bad gateway"})])
    instruction = _instruction()
    with pytest.raises(GabAmbiguousSubmission):
        client.submit_instruction(instruction, _authorization(client, instruction))
    assert len(session.calls) == 1


def test_settlement_evidence_requires_its_own_bound_approval():
    client, session = _client([FakeResponse(201, {"status": "RECEIVED"})])
    evidence = SettlementEvidence(
        instruction_id="KNT-GAB-TEST-0001",
        evidence_type="BANK_STATEMENT_LINE",
        evidence_reference="STMT-2026-11-01-0001",
        amount="1.00",
        currency="ZAR",
        document_sha256="a" * 64,
    )
    _, fp = client.build_settlement_evidence_payload(evidence)
    instruction = _instruction()
    wrong = _authorization(client, instruction)
    with pytest.raises(GabTransmissionBlocked):
        client.submit_settlement_evidence(evidence, wrong)
    right = _authorization(client, instruction, payload_fingerprint=fp)
    assert client.submit_settlement_evidence(evidence, right).status_code == 201
    assert session.calls[0]["url"].endswith("/api/v1/fiat/settlement-evidence")


# -- Rev-3 FIAT_CREDIT submission -------------------------------------------


def _fiat_credit(client, **overrides):
    base = dict(
        external_reference="KORE-CYRUS-USD-9500000-20261102-01",
        currency="USD",
        declared_amount="9500000.00",
        beneficiary_account_number="GAB-LGR-CYRUS-USD-201516062407",
    )
    base.update(overrides)
    return client.build_fiat_credit_payload(**base)


def _fiat_authorization(client, payload, fp, **overrides):
    base = dict(
        runbook_id=gab.GAB_FIAT_CREDIT_RUNBOOK_ID,
        confirmation_phrase=(
            gab.GAB_RUNBOOK_CONFIRMATION_PHRASES[gab.GAB_FIAT_CREDIT_RUNBOOK_ID]
        ),
        approval_envelope_id="env-0002",
        payload_fingerprint=fp,
        maker="maker@korenet.cloud",
        checker="checker@korenet.cloud",
        pnr_armed=True,
        kill_switch_clear=True,
    )
    base.update(overrides)
    return GabSubmissionAuthorization(**base)


def test_fiat_credit_payload_matches_gab_rev3_contract():
    client, _ = _client([])
    payload, fp = _fiat_credit(client)
    assert payload == {
        "externalReference": "KORE-CYRUS-USD-9500000-20261102-01",
        "instructionType": "FIAT_CREDIT",
        "currency": "USD",
        "declaredAmount": "9500000.00",
        "beneficiary": {"accountNumber": "GAB-LGR-CYRUS-USD-201516062407"},
        "sender": {"institutionId": SENDER},
    }
    assert fp.startswith("sha256:") and len(fp) == 71


def test_fiat_credit_submit_blocked_without_authorization():
    client, session = _client([])
    payload, _ = _fiat_credit(client)
    with pytest.raises(GabTransmissionBlocked):
        client.submit_fiat_credit_instruction(
            payload, "KORE_CYRUS_USD_9500000_20261102_01", None
        )
    assert session.calls == []


def test_fiat_credit_submit_blocked_when_disabled():
    client, session = _client([], enabled=False)
    payload, fp = _fiat_credit(client)
    with pytest.raises(GabTransmissionBlocked, match="ENABLED is off"):
        client.submit_fiat_credit_instruction(
            payload,
            "KORE_CYRUS_USD_9500000_20261102_01",
            _fiat_authorization(client, payload, fp),
        )
    assert session.calls == []


def test_fiat_credit_approval_cannot_be_reused_for_a_different_payload():
    client, session = _client([])
    payload, fp = _fiat_credit(client)
    authorization = _fiat_authorization(client, payload, fp)
    tampered = dict(payload, declaredAmount="9500000.01")
    with pytest.raises(GabTransmissionBlocked, match="different payload"):
        client.submit_fiat_credit_instruction(
            tampered, "KORE_CYRUS_USD_9500000_20261102_01", authorization
        )
    assert session.calls == []


def test_fiat_credit_rejects_bad_idempotency_key():
    client, session = _client([])
    payload, fp = _fiat_credit(client)
    with pytest.raises(GabValidationError, match="Idempotency-Key"):
        client.submit_fiat_credit_instruction(
            payload, "bad key!", _fiat_authorization(client, payload, fp)
        )
    assert session.calls == []


def test_fiat_credit_success_is_signed_and_never_claims_funds(_capture_events):
    client, session = _client([FakeResponse(202, {"status": "ACCEPTED"})])
    payload, fp = _fiat_credit(client)
    response = client.submit_fiat_credit_instruction(
        payload,
        "KORE_CYRUS_USD_9500000_20261102_01",
        _fiat_authorization(client, payload, fp),
    )
    assert response.status_code == 202
    call = session.calls[0]
    assert call["url"].endswith("/api/v1/fiat/instructions")
    assert call["headers"]["Idempotency-Key"] == "KORE_CYRUS_USD_9500000_20261102_01"
    assert json.loads(call["data"]) == payload
    public_key = PRIVATE_KEY.public_key()
    assert verify_gfs1(
        "POST",
        "/api/v1/fiat/instructions",
        call["headers"],
        call["data"],
        public_key,
    )
    accepted = [
        p for _, p in _capture_events if p["eventType"] == "GabInstructionAccepted"
    ][0]
    assert accepted["fundsReceiptConfirmed"] is False
    assert "GAB-LGR-CYRUS" not in json.dumps(accepted)


# -- settlement truth ------------------------------------------------------


STATEMENT_LINE = {
    "amount": "1.00",
    "currency": "ZAR",
    "reference": "GAB-INTEG-TEST-01",
    "source": "statement:FNB",
}


@pytest.mark.parametrize(
    "responses, evidence, verdict",
    [
        ([FakeResponse(404)], None, "NO_SETTLEMENT_RECORD"),
        ([FakeResponse(200, {"status": "PENDING"})], None, "INSTRUCTION_NOT_SETTLED"),
        ([FakeResponse(200, {"status": "REJECTED"})], None, "SETTLEMENT_FAILED"),
        (
            [
                FakeResponse(200, {"status": "SETTLED"}),
                FakeResponse(200, {"status": "UNMATCHED"}),
            ],
            None,
            "SETTLEMENT_REPORTED_UNRECONCILED",
        ),
        (
            [
                FakeResponse(200, {"status": "SETTLED"}),
                FakeResponse(200, {"status": "MATCHED"}),
            ],
            None,
            "RECONCILED_PENDING_INDEPENDENT_EVIDENCE",
        ),
        (
            [
                FakeResponse(200, {"status": "SETTLED"}),
                FakeResponse(200, {"status": "MATCHED"}),
            ],
            {**STATEMENT_LINE, "amount": "10.00"},
            "INDEPENDENT_EVIDENCE_MISMATCH",
        ),
        (
            [
                FakeResponse(200, {"status": "SETTLED"}),
                FakeResponse(200, {"status": "MATCHED"}),
            ],
            STATEMENT_LINE,
            "BENEFICIARY_CREDIT_VERIFIED",
        ),
    ],
)
def test_credit_requires_settlement_reconciliation_and_independent_evidence(
    responses, evidence, verdict
):
    client, _ = _client(responses)
    result = client.assess_beneficiary_credit(_instruction(), evidence)
    assert result["verdict"] == verdict
    assert result["beneficiaryCreditVerified"] is (
        verdict == "BENEFICIARY_CREDIT_VERIFIED"
    )


# -- probe -----------------------------------------------------------------


def test_probe_reports_tunnel_down():
    client, _ = _client(
        [FakeResponse(530, text="error code: 1033", headers={"CF-Ray": "abc"})]
    )
    report = client.probe()
    assert report["verdict"] == "CLOUDFLARE_TUNNEL_DOWN"
    assert report["cfRay"] == "abc"


def test_probe_reports_auth_enforced():
    client, session = _client(
        [FakeResponse(200, text="<html>GAB</html>"), FakeResponse(401)]
    )
    report = client.probe()
    assert report["verdict"] == "REACHABLE_AUTH_ENFORCED"
    assert "Authorization" not in (session.calls[1]["headers"] or {})


def test_connectivity_check_404_gfs_not_found_is_candidate_pass(_capture_events):
    client, session = _client(
        [
            FakeResponse(
                404,
                {"error": {"code": "GFS_NOT_FOUND", "correlationId": "GFC-42"}},
                headers={"X-Correlation-ID": "GFC-42", "Date": "Sun, 01 Nov 2026"},
            )
        ]
    )
    report = client.connectivity_check()
    assert report["verdict"] == "SIGNED_REQUEST_ACCEPTED_PENDING_GAB_AUDIT_MATCH"
    assert report["gabCorrelationId"] == "GFC-42"
    assert report["statusCode"] == 404 and report["gabErrorCode"] == "GFS_NOT_FOUND"
    call = session.calls[0]
    assert call["url"].endswith("/api/v1/fiat/instructions/connectivity-check")
    assert call["data"] is None
    assert CREDENTIAL not in json.dumps(_capture_events)


@pytest.mark.parametrize(
    "response, verdict",
    [
        (FakeResponse(404, text="Not Found"), "UNEXPECTED_RESPONSE"),
        (
            FakeResponse(401, {"error": {"code": "GFS_AUTHENTICATION_FAILED"}}),
            "AUTHENTICATION_REJECTED",
        ),
        (FakeResponse(409, {"error": {"code": "GFS_REPLAY"}}), "NONCE_REPLAY_REJECTED"),
        (FakeResponse(530, text="error code: 1033"), "GATEWAY_UNAVAILABLE"),
    ],
)
def test_connectivity_check_other_outcomes_are_not_a_pass(response, verdict):
    client, session = _client([response])
    assert client.connectivity_check()["verdict"] == verdict
    assert len(session.calls) == 1


@pytest.mark.parametrize(
    "headers, body_cid",
    [({}, None), ({"X-Correlation-ID": "GFC-1"}, "GFC-2")],
)
def test_connectivity_check_needs_one_consistent_gab_correlation_id(headers, body_cid):
    error = {"code": "GFS_NOT_FOUND"}
    if body_cid:
        error["correlationId"] = body_cid
    client, _ = _client([FakeResponse(404, {"error": error}, headers=headers)])
    assert client.connectivity_check()["verdict"] == "UNEXPECTED_RESPONSE"


def test_connectivity_check_uses_body_correlation_id_when_header_missing():
    client, _ = _client(
        [
            FakeResponse(
                404, {"error": {"code": "GFS_NOT_FOUND", "correlationId": "GFC-7"}}
            )
        ]
    )
    report = client.connectivity_check()
    assert report["verdict"] == "SIGNED_REQUEST_ACCEPTED_PENDING_GAB_AUDIT_MATCH"
    assert report["gabCorrelationId"] == "GFC-7"


def test_key_id_with_nondefault_prefix_is_accepted():
    key_id = derive_key_id(PRIVATE_KEY.public_key(), prefix="pilot-gab")
    _config(key_id=key_id).validate()


def test_key_id_for_another_key_is_rejected():
    other = derive_key_id(Ed25519PrivateKey.generate().public_key())
    with pytest.raises(gab.GabConfigurationError, match="does not match"):
        _config(key_id=other).validate()


def test_keygen_writes_public_material_and_0600_private(tmp_path):
    import importlib.util
    import os
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "gab_keygen",
        Path(__file__).resolve().parents[1] / "Scripts/ops/aceudo_gab_h2h_keygen.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main(["--out", str(tmp_path)]) == 0
    onboarding = json.loads((tmp_path / "gab-h2h-onboarding.json").read_text())
    assert onboarding["keyId"].startswith("korenet-gab-")
    assert "PRIVATE" not in (tmp_path / "gab-h2h-signing-public.pem").read_text()
    private = tmp_path / "gab-h2h-signing-private.pem"
    if os.name == "posix":
        assert oct(os.stat(private).st_mode & 0o777) == "0o600"
    key = gab.load_private_key(private.read_text())
    assert gab.derive_key_id(key.public_key()) == onboarding["keyId"]

"""Tests for the KoreNet FNB Agent.Node.

MODULE-PURGE PREAMBLE (required, not decorative): sibling services under
services/ all define top-level ``config.py`` / ``app.py`` / ``eventbus.py``. With
pytest's default prepend import mode the first suite to import wins and a sibling
suite then receives the wrong module. A tests/conftest.py purge does NOT fix it —
pytest imports every conftest before any test module — so the purge must be
inline, here, at the top.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

for _name in (
    "app",
    "config",
    "eventbus",
    "probe",
    "schemas",
    "shadow_ledger",
    "states",
    "handshake",
    "readiness",
    "peer",
):
    sys.modules.pop(_name, None)

SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import handshake  # noqa: E402
import probe  # noqa: E402
import pytest  # noqa: E402
import readiness  # noqa: E402
import shadow_ledger as sl  # noqa: E402
import states  # noqa: E402
from states import Check, State, Verdict  # noqa: E402

import config as config_module  # noqa: E402
import schemas  # noqa: E402


# ---------------------------------------------------------------- fixtures
def _build_config(**overrides):
    env = {
        "FNB_ENVIRONMENT": "production",
        "KORENET_REGION": "southafricanorth",
        **overrides,
    }
    saved = {k: os.environ.get(k) for k in env}
    os.environ.update({k: v for k, v in env.items() if v is not None})
    for k, v in env.items():
        if v is None:
            os.environ.pop(k, None)
    try:
        return config_module.load_config()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class _StubPublisher:
    def __init__(self, *, available=True, reachable=True):
        self._available = available
        self._reachable = reachable

    def sdk_available(self):
        return self._available

    def enabled(self):
        return self._available

    def verify(self):
        return (self._reachable, "ok" if self._reachable else "unreachable")


class _StubStore:
    def __init__(self, *, configured=True, ok=True, vault_resolves=True):
        self._configured = configured
        self._ok = ok
        self._vault_resolves = vault_resolves

    def configured(self):
        return self._configured

    def verify_primary(self):
        return self._ok, "primary"

    def verify_shadow(self):
        return self._ok, "shadow"

    def verify_sync_pipeline(self):
        return self._ok, "sync"

    def verify_reconciliation(self):
        return self._ok, "recon"

    def verify_vault(self, vault_id):
        if self._vault_resolves:
            return True, f"resolved: {vault_id} (ZAR), locked=False"
        return False, f"{vault_id} is not present in the canonical vault store"

    def metrics(self):
        return {}


def _all_pass_checks():
    names = [
        states.CONFIGURATION,
        states.NODE,
        states.DEPLOYMENT,
        states.SERVICE_BUS,
        states.VAULT,
        states.PRIMARY_LEDGER,
        states.SHADOW_LEDGER,
        states.BANK_AGENT,
        states.DNS,
        states.NETWORK,
        states.TLS,
        states.CERTIFICATE_CHAIN,
        states.CLOCK,
        states.LEDGER_SYNC,
        states.RECONCILIATION,
        states.MONITORING,
        states.AUDIT,
        states.CREDENTIALS,
        states.AUTHENTICATION,
        states.MTLS,
        states.ENDPOINT,
    ]
    return [Check(n, Verdict.PASS, "ok") for n in names]


# ---------------------------------------------------------------- config
def test_environment_must_be_known():
    with pytest.raises(config_module.ConfigurationError):
        _build_config(FNB_ENVIRONMENT="staging")


def test_qa_endpoint_rejected_on_production_node():
    """A QA base URL in a production node would green the production rail off
    sandbox data. That is the exact false-positive this guard exists to stop."""
    with pytest.raises(config_module.ConfigurationError) as exc:
        _build_config(
            FNB_ENVIRONMENT="production",
            FNB_API_BASE="https://api.p.fnb.co.za/apigateway",
            FNB_ENDPOINT_ENVIRONMENT="qa",
        )
    assert "refusing to report production readiness" in str(exc.value)


def test_production_endpoint_rejected_on_qa_node():
    with pytest.raises(config_module.ConfigurationError):
        _build_config(
            FNB_ENVIRONMENT="qa",
            FNB_API_BASE="https://api.p.fnb.co.za/apigateway",
            FNB_ENDPOINT_ENVIRONMENT="production",
        )


def test_endpoint_without_declared_environment_is_refused():
    """The FNB gateway hostname does not identify the environment, so an
    undeclared endpoint must fail closed rather than be assumed production."""
    with pytest.raises(config_module.ConfigurationError) as exc:
        _build_config(
            FNB_ENVIRONMENT="production",
            FNB_API_BASE="https://api.p.fnb.co.za/apigateway",
        )
    assert "FNB_ENDPOINT_ENVIRONMENT" in str(exc.value)


def test_declared_endpoint_matching_node_environment_is_accepted():
    cfg = _build_config(
        FNB_ENVIRONMENT="production",
        FNB_API_BASE="https://api.p.fnb.co.za/apigateway",
        FNB_ENDPOINT_ENVIRONMENT="production",
    )
    assert cfg.endpoint == "https://api.p.fnb.co.za/apigateway"


def test_identical_client_id_and_secret_are_not_distinct():
    cfg = _build_config(FNB_CLIENT_ID="SAMEVALUE1", FNB_CLIENT_SECRET="SAMEVALUE1")
    assert cfg.oauth_credentials_present is True
    assert cfg.oauth_credentials_distinct is False


def test_credential_fingerprints_never_expose_values():
    cfg = _build_config(FNB_CLIENT_ID="abc123", FNB_CLIENT_SECRET="xyz789")
    prints = cfg.credential_fingerprints()
    assert prints["clientId"] != "abc123"
    assert len(prints["clientId"]) == 12
    assert prints["clientId"] != prints["clientSecret"]


def test_retry_backoff_is_deterministic_and_capped():
    cfg = _build_config()
    policy = cfg.retry_policy
    assert policy.backoff_for(1) == policy.initial_backoff_s
    assert policy.backoff_for(2) == policy.initial_backoff_s * policy.multiplier
    assert policy.backoff_for(50) == policy.max_backoff_s


def test_public_descriptor_contains_no_secret_values():
    cfg = _build_config(FNB_CLIENT_ID="realid", FNB_CLIENT_SECRET="realsecret")
    blob = str(cfg.public_descriptor())
    assert "realid" not in blob
    assert "realsecret" not in blob


# ---------------------------------------------------------------- state machine
def test_all_pass_without_activation_reports_sync_ready_not_production():
    result = states.evaluate(_all_pass_checks(), production_enabled=False)
    assert result.state is State.SYNC_READY
    assert result.production_ready is False
    assert any("activation gate" in g for g in result.blocking_gaps)


def test_all_pass_with_activation_reports_production_ready():
    result = states.evaluate(_all_pass_checks(), production_enabled=True)
    assert result.state is State.PRODUCTION_READY
    assert result.production_ready is True


def test_missing_credentials_reports_credential_pending():
    checks = [
        (
            c
            if c.name != states.CREDENTIALS
            else Check(states.CREDENTIALS, Verdict.PENDING, "absent")
        )
        for c in _all_pass_checks()
    ]
    result = states.evaluate(checks, production_enabled=True)
    assert result.state is State.CREDENTIAL_PENDING
    assert result.production_ready is False


def test_blocked_network_reports_network_blocked():
    checks = [
        (
            c
            if c.name != states.NETWORK
            else Check(states.NETWORK, Verdict.BLOCKED, "timeout")
        )
        for c in _all_pass_checks()
    ]
    assert (
        states.evaluate(checks, production_enabled=True).state is State.NETWORK_BLOCKED
    )


def test_missing_endpoint_reports_endpoint_pending():
    checks = [
        (
            c
            if c.name != states.ENDPOINT
            else Check(states.ENDPOINT, Verdict.PENDING, "absent")
        )
        for c in _all_pass_checks()
    ]
    assert (
        states.evaluate(checks, production_enabled=True).state is State.ENDPOINT_PENDING
    )


def test_broken_configuration_is_terminal():
    checks = [
        (
            c
            if c.name != states.CONFIGURATION
            else Check(states.CONFIGURATION, Verdict.FAIL, "bad")
        )
        for c in _all_pass_checks()
    ]
    assert states.evaluate(checks, production_enabled=True).state is State.FAILED


def test_an_unevaluated_check_is_never_treated_as_a_pass():
    """Absent must not mean satisfied — that is how a probe that silently failed
    to run becomes a green readiness report."""
    checks = [c for c in _all_pass_checks() if c.name != states.SERVICE_BUS]
    result = states.evaluate(checks, production_enabled=True)
    assert result.state is not State.PRODUCTION_READY
    assert any(states.SERVICE_BUS in g for g in result.blocking_gaps)


def test_production_ready_is_unreachable_with_any_failing_check():
    for name in (
        states.VAULT,
        states.SHADOW_LEDGER,
        states.LEDGER_SYNC,
        states.RECONCILIATION,
    ):
        checks = [
            c if c.name != name else Check(name, Verdict.FAIL, "down")
            for c in _all_pass_checks()
        ]
        result = states.evaluate(checks, production_enabled=True)
        assert result.state is not State.PRODUCTION_READY, name


# ---------------------------------------------------------------- probe safety
@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_mutating_methods_are_refused(method):
    with pytest.raises(probe.UnsafeProbeError):
        probe.assert_probe_safe(method, "/health")


@pytest.mark.parametrize(
    "path",
    [
        "/paymentExecution/initiate/v1",
        "/transfer",
        "/v1/payments",
        "/accounts/123/DEBIT",
        "/settlement/release",
        "/reversal",
    ],
)
def test_money_moving_paths_are_refused_even_with_get(path):
    with pytest.raises(probe.UnsafeProbeError):
        probe.assert_probe_safe("GET", path)


def test_safe_paths_are_permitted():
    for path in ("/", "/health", "/status", "/openapi.json"):
        probe.assert_probe_safe("GET", path)


def test_probe_http_refuses_unsafe_path_before_opening_a_socket():
    with pytest.raises(probe.UnsafeProbeError):
        probe.probe_http(
            "https://example.invalid", method="GET", path="/payments/initiate"
        )


def test_dns_probe_reports_failure_for_unresolvable_host():
    check = probe.probe_dns("nonexistent.invalid.korenet-test", timeout=2.0)
    assert check.verdict in (Verdict.FAIL, Verdict.BLOCKED)


def test_credentials_probe_fails_on_identical_placeholder_pair():
    cfg = _build_config(FNB_CLIENT_ID="PLACEHOLD", FNB_CLIENT_SECRET="PLACEHOLD")
    check = probe.probe_credentials(cfg)
    assert check.verdict is Verdict.FAIL
    assert "placeholder" in check.detail.lower()


def test_credentials_probe_pending_when_transport_missing():
    cfg = _build_config(FNB_CLIENT_ID="id-value", FNB_CLIENT_SECRET="secret-value")
    check = probe.probe_credentials(cfg)
    assert check.verdict is Verdict.PENDING
    assert "transport" in check.detail.lower()


def test_authentication_never_passes_without_credentials():
    cfg = _build_config()
    creds = probe.probe_credentials(cfg)
    auth = probe.probe_authentication(cfg, creds)
    assert auth.verdict is not Verdict.PASS


def test_clock_probe_flags_excessive_skew():
    future = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime(
        "%a, %d %b %Y %H:%M:%S GMT"
    )
    assert probe.probe_clock(future, 120).verdict is Verdict.FAIL


def test_clock_probe_passes_within_tolerance():
    now = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
    assert probe.probe_clock(now, 120).verdict is Verdict.PASS


def test_service_bus_probe_pending_when_namespace_unset():
    cfg = _build_config(SERVICE_BUS_NAMESPACE_FQDN="")
    check = probe.probe_service_bus(cfg, publisher=_StubPublisher())
    assert check.verdict is Verdict.PENDING
    assert "korenet-eventbus" in check.detail


def test_vault_probe_rejects_unknown_permission():
    cfg = _build_config(
        FNB_VAULT_REFERENCE="VAULT-X",
        FNB_VAULT_PERMISSIONS="READ_LEDGER,DELETE_EVERYTHING",
    )
    assert probe.probe_vault(cfg).verdict is Verdict.FAIL


def test_vault_probe_pending_without_a_binding():
    assert (
        probe.probe_vault(_build_config(), store=_StubStore()).verdict
        is Verdict.PENDING
    )


def test_vault_probe_fails_when_the_vault_does_not_resolve():
    """A configured string is not a vault. Passing on presence alone is the
    orphan-reference class that left 83 account references pointing at vaults
    present in neither store."""
    cfg = _build_config(FNB_VAULT_REFERENCE="FNB-ZAR-VAULT-TYPO-000")
    check = probe.probe_vault(cfg, store=_StubStore(vault_resolves=False))
    assert check.verdict is Verdict.FAIL
    assert "does not resolve" in check.detail


def test_vault_probe_passes_only_when_the_vault_actually_resolves():
    cfg = _build_config(FNB_VAULT_REFERENCE="FNB-ZAR-VAULT-TREASURY-627921")
    check = probe.probe_vault(cfg, store=_StubStore(vault_resolves=True))
    assert check.verdict is Verdict.PASS
    assert check.evidence["resolution"]


def test_vault_probe_cannot_confirm_without_the_datastore():
    """Unverifiable is PENDING, never PASS — an unreachable store must not be
    read as 'the vault is fine'."""
    cfg = _build_config(FNB_VAULT_REFERENCE="FNB-ZAR-VAULT-TREASURY-627921")
    check = probe.probe_vault(cfg, store=_StubStore(configured=False))
    assert check.verdict is Verdict.PENDING
    assert "cannot be verified" in check.detail


# ---------------------------------------------------------------- schemas
def test_event_envelope_is_complete_and_hash_verifies():
    event = schemas.build_event(
        event_type=schemas.AGENT_HEARTBEAT,
        producer="fnb-agent-node",
        environment="production",
        bank_id="FNB",
        node_id="node-1",
        correlation_id="c-1",
        payload={"status": "alive"},
    )
    schemas.verify_event(event)
    assert event["schemaVersion"] == schemas.SCHEMA_VERSION
    assert event["payloadHash"] == schemas.payload_hash({"status": "alive"})


def test_payload_hash_is_order_independent():
    assert schemas.payload_hash({"a": 1, "b": 2}) == schemas.payload_hash(
        {"b": 2, "a": 1}
    )


def test_tampered_payload_fails_verification():
    event = schemas.build_event(
        event_type=schemas.AGENT_HEARTBEAT,
        producer="p",
        environment="production",
        bank_id="FNB",
        node_id="n",
        correlation_id="c",
        payload={"amount": "1.00"},
    )
    event["payload"]["amount"] = "1000000.00"
    with pytest.raises(schemas.SchemaViolation):
        schemas.verify_event(event)


@pytest.mark.parametrize(
    "key",
    ["clientSecret", "password", "apiKey", "transport_cert_password", "bearerToken"],
)
def test_secret_shaped_keys_are_refused_in_payloads(key):
    with pytest.raises(schemas.SchemaViolation):
        schemas.build_event(
            event_type=schemas.AGENT_HEARTBEAT,
            producer="p",
            environment="production",
            bank_id="FNB",
            node_id="n",
            correlation_id="c",
            payload={key: "value"},
        )


def test_nested_secret_keys_are_also_refused():
    with pytest.raises(schemas.SchemaViolation):
        schemas.build_event(
            event_type=schemas.AGENT_HEARTBEAT,
            producer="p",
            environment="production",
            bank_id="FNB",
            node_id="n",
            correlation_id="c",
            payload={"auth": {"nested": {"clientSecret": "x"}}},
        )


def test_correlation_id_is_mandatory():
    with pytest.raises(schemas.SchemaViolation):
        schemas.build_event(
            event_type=schemas.AGENT_HEARTBEAT,
            producer="p",
            environment="production",
            bank_id="FNB",
            node_id="n",
            correlation_id="",
            payload={},
        )


def test_every_event_type_maps_to_an_existing_topic():
    for event_type in schemas.EVENT_TYPES:
        assert schemas.topic_for(event_type)


def test_unknown_event_type_is_refused():
    with pytest.raises(schemas.SchemaViolation):
        schemas.build_event(
            event_type="TotallyMadeUp",
            producer="p",
            environment="production",
            bank_id="FNB",
            node_id="n",
            correlation_id="c",
            payload={},
        )


# ---------------------------------------------------------------- shadow ledger
_RAW = {
    "bankTransactionId": "FNB-TXN-0001",
    "uetr": "3f2d6f2e-5b4a-4c1d-9a2b-7e6f5d4c3b2a",
    "endToEndId": "E2E-1",
    "accountId": "62792142095",
    "valueDate": "2026-09-12",
    "amount": "1500.50",
    "currency": "zar",
    "direction": "credit",
    "status": "BOOKED",
    "eventTimestamp": "2026-09-12T10:15:00Z",
}


def _canon(**overrides):
    return sl.canonicalize(
        {**_RAW, **overrides},
        bank_id="FNB",
        environment="production",
        source_node_id="bank",
        destination_node_id="korenet",
    )


def test_canonicalisation_normalises_case_and_amount():
    c = _canon()
    assert c["currency"] == "ZAR"
    assert c["direction"] == "CREDIT"
    assert c["amount"] == "1500.500000"


def test_idempotency_key_is_stable_across_equivalent_representations():
    a = sl.derive_idempotency_key(_canon(amount="1500.50", currency="ZAR"))
    b = sl.derive_idempotency_key(_canon(amount="1500.5000", currency="zar"))
    assert a == b


def test_uetr_alone_determines_identity_when_present():
    """A UETR is globally unique per SWIFT gpi, so the same UETR IS the same
    payment. Mixing amount into the key would let one payment post twice merely
    because the bank restated it — the opposite of what idempotency is for."""
    assert sl.derive_idempotency_key(_canon()) == sl.derive_idempotency_key(
        _canon(amount="1500.51")
    )


def test_conflicting_restatement_under_one_uetr_is_detectable():
    """Collapsing on UETR is correct, but the canonical hash must still diverge
    so a bank restating different content under the same identifier is caught
    rather than silently absorbed."""
    a = sl.canonical_hash(_canon())
    b = sl.canonical_hash(_canon(amount="1500.51"))
    assert a != b


def test_envelope_drift_is_not_a_bank_observation_change():
    """Transport annotations (correlationId, externalReference, eventTimestamp)
    are not bank-stated economic content. A redelivery differing only in the
    envelope is the same observation, not an integrity conflict."""
    stored = _canon()
    drifted = _canon(
        correlationId="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        externalReference="STMT-63002389385-ffffffff",
        eventTimestamp="2026-09-12T11:59:59Z",
    )
    assert sl.canonical_hash(stored) != sl.canonical_hash(drifted)
    assert sl._same_bank_observation(stored, drifted)


def test_economic_drift_is_not_the_same_observation():
    stored = _canon()
    for field, value in (
        ("amount", "1500.51"),
        ("currency", "USD"),
        ("direction", "DEBIT"),
        ("valueDate", "2026-09-13"),
        ("bankTransactionId", "FNB-OTHER-REF"),
        ("accountId", "99999999999"),
        ("uetr", "b8d4f2a1-3e5c-4a7b-9d0f-1a2b3c4d5e6f"),
    ):
        assert not sl._same_bank_observation(stored, _canon(**{field: value})), field


def test_same_bank_observation_tolerates_jsonb_roundtrip():
    """Stored canonicals come back from jsonb as plain JSON; the comparison
    must tolerate the decode, not compare native types."""
    stored_json = json.loads(schemas.canonical_json(_canon()))
    assert sl._same_bank_observation(stored_json, _canon())


def test_idempotency_key_changes_when_amount_changes_without_uetr():
    """Without a UETR the key falls back to reference + economic content, so a
    different amount is a different event."""
    base = _canon(uetr="")
    other = _canon(uetr="", amount="1500.51")
    assert sl.derive_idempotency_key(base) != sl.derive_idempotency_key(other)


def test_idempotency_key_differs_across_environments():
    qa = sl.canonicalize(
        _RAW,
        bank_id="FNB",
        environment="qa",
        source_node_id="bank",
        destination_node_id="korenet",
    )
    assert sl.derive_idempotency_key(_canon()) != sl.derive_idempotency_key(qa)


def test_malformed_uetr_is_not_used_as_the_identity_basis():
    """A hand-typed sequential 'UETR' has been presented as real in this estate.
    It must not silently become the deduplication key."""
    bad = _canon(uetr="d4e5f6a7-b8c9-0123-defa-456789012345")
    assert bad["uetrValid"] is False
    assert bad["uetr"] is None
    assert bad["uetrAsStated"] == "d4e5f6a7-b8c9-0123-defa-456789012345"
    # Falls back to bank transaction id, so it is still deduplicable.
    assert sl.derive_idempotency_key(bad)


def test_event_with_no_usable_identifier_is_refused():
    canonical = _canon(uetr="", bankTransactionId="", endToEndId="")
    with pytest.raises(sl.UnidentifiableEventError):
        sl.derive_idempotency_key(canonical)


def test_amount_beyond_six_decimals_is_refused_not_rounded():
    with pytest.raises(sl.CanonicalisationError):
        _canon(amount="1.0000005")


@pytest.mark.parametrize("bad", ["", "Z", "ZARR", "12"])
def test_invalid_currency_is_refused(bad):
    with pytest.raises(sl.CanonicalisationError):
        _canon(currency=bad)


def test_invalid_direction_is_refused():
    with pytest.raises(sl.CanonicalisationError):
        _canon(direction="SIDEWAYS")


def test_missing_event_timestamp_is_refused():
    with pytest.raises(sl.CanonicalisationError):
        sl.canonicalize(
            {k: v for k, v in _RAW.items() if k != "eventTimestamp"},
            bank_id="FNB",
            environment="production",
            source_node_id="b",
            destination_node_id="k",
        )


@pytest.mark.parametrize(
    "value,expected",
    [
        ("3f2d6f2e-5b4a-4c1d-9a2b-7e6f5d4c3b2a", True),
        ("d4e5f6a7-b8c9-0123-defa-456789012345", False),  # version nibble is not 4
        ("not-a-uuid", False),
        ("", False),
        (None, False),
    ],
)
def test_uetr_validation(value, expected):
    assert sl.is_valid_uetr(value) is expected


# ---------------------------------------------------------------- reconciliation
def _primary(**overrides):
    return {
        "amount": "1500.50",
        "currency": "ZAR",
        "direction": "CREDIT",
        "uetr": _RAW["uetr"],
        "eventTimestamp": _RAW["eventTimestamp"],
        **overrides,
    }


def test_reconcile_matches_identical_sides():
    verdict, _ = sl.reconcile(_canon(), _primary())
    assert verdict == "MATCHED"


def test_reconcile_reports_missing_when_primary_absent():
    assert sl.reconcile(_canon(), None)[0] == "MISSING"


def test_reconcile_reports_duplicate():
    assert sl.reconcile(_canon(), _primary(), duplicates=2)[0] == "DUPLICATE"


@pytest.mark.parametrize(
    "primary", [{"uetr": None}, {"uetr": None, "matchedBy": "uetr"}]
)
def test_reconcile_requires_shared_transaction_identity(primary):
    verdict, difference = sl.reconcile(_canon(), _primary(**primary))
    assert verdict == "REFERENCE_MISMATCH"
    assert difference["reason"] == "TRANSACTION_IDENTITY_UNRESOLVED"


def test_reconcile_rejects_conflicting_secondary_identifier():
    verdict, difference = sl.reconcile(
        _canon(correlationId="bank-correlation"),
        _primary(correlationId="other-correlation", matchedBy="uetr"),
    )
    assert verdict == "REFERENCE_MISMATCH"
    assert difference["reason"] == "IDENTIFIER_CONFLICT"


@pytest.mark.parametrize("field", ["correlationId", "externalReference"])
def test_reconcile_accepts_explicit_fallback_identity(field):
    canonical = _canon(uetr="", **{field: "reference-1"})
    primary = _primary(uetr=None, matchedBy=field, **{field: "reference-1"})
    assert sl.reconcile(canonical, primary)[0] == "MATCHED"


@pytest.mark.parametrize("field", ["correlationId", "externalReference"])
def test_non_uetr_references_are_case_sensitive(field):
    canonical = _canon(uetr="", **{field: "Reference-1"})
    primary = _primary(uetr=None, matchedBy=field, **{field: "reference-1"})
    assert sl.reconcile(canonical, primary)[0] == "REFERENCE_MISMATCH"


def test_amount_and_bank_transaction_id_do_not_replace_canonical_identity():
    canonical = _canon(uetr="", correlationId=None, externalReference=None)
    primary = _primary(uetr=None, bankTransactionId=canonical["bankTransactionId"])
    assert sl.reconcile(canonical, primary)[0] == "REFERENCE_MISMATCH"


def test_uetr_uuid_case_does_not_change_identity():
    assert sl.reconcile(_canon(), _primary(uetr=_RAW["uetr"].upper()))[0] == "MATCHED"


@pytest.mark.parametrize(
    "override,expected",
    [
        ({"amount": "1500.51"}, "AMOUNT_MISMATCH"),
        ({"currency": "USD"}, "CURRENCY_MISMATCH"),
        ({"uetr": "11111111-2222-4333-8444-555555555555"}, "REFERENCE_MISMATCH"),
        ({"direction": "DEBIT"}, "STATE_MISMATCH"),
        ({"eventTimestamp": "2026-08-01T10:15:00Z"}, "TIMESTAMP_EXCEPTION"),
    ],
)
def test_reconcile_reports_each_mismatch_class(override, expected):
    assert sl.reconcile(_canon(), _primary(**override))[0] == expected


def test_one_cent_difference_is_a_break_not_a_rounding_opinion():
    verdict, diff = sl.reconcile(_canon(), _primary(amount="1500.49"))
    assert verdict == "AMOUNT_MISMATCH"
    assert diff["amount"]["primary"] == "1500.490000"


def test_no_reconcile_path_forces_a_mismatch_to_matched():
    """Property check: every mismatched input must produce a non-MATCHED verdict."""
    for override in (
        {"amount": "0.01"},
        {"currency": "GBP"},
        {"direction": "DEBIT"},
        {"uetr": "99999999-8888-4777-8666-555555555555"},
    ):
        assert sl.reconcile(_canon(), _primary(**override))[0] != "MATCHED"


def test_unconfigured_store_reports_unconfigured_and_never_pretends():
    store = sl.LedgerStore(connection_string="")
    assert store.configured() is False
    assert store.verify_shadow()[0] is False
    assert store.metrics() == {}


# ---------------------------------------------------------------- handshake
def _offer(**overrides):
    return {
        "nodeId": "bankface.fnb.production.southafricanorth",
        "bankId": "FNB",
        "environment": "production",
        "protocol": "korenet.bank-rail",
        "protocolVersion": "1.0",
        "schemaVersions": ["1.0.0"],
        "capabilities": ["OBSERVE_TRANSACTION", "RETRIEVE_BALANCE"],
        **overrides,
    }


def test_handshake_accepts_a_compatible_peer():
    cfg = _build_config()
    result = handshake.negotiate(_offer(), cfg)
    assert result["accepted"] is True
    assert "OBSERVE_TRANSACTION" in result["agreed"]["ledgerOperations"]


def test_handshake_rejects_incompatible_major_version():
    with pytest.raises(handshake.HandshakeRejected):
        handshake.negotiate(_offer(protocolVersion="2.0"), _build_config())


def test_handshake_rejects_cross_environment_pairing():
    """A QA peer greeting a production node is how sandbox data becomes
    'production truth'. Always a rejection."""
    with pytest.raises(handshake.HandshakeRejected) as exc:
        handshake.negotiate(_offer(environment="qa"), _build_config())
    assert "environment mismatch" in str(exc.value)


def test_handshake_rejects_a_different_bank():
    with pytest.raises(handshake.HandshakeRejected):
        handshake.negotiate(_offer(bankId="ABSA"), _build_config())


def test_handshake_rejects_unknown_schema_version():
    with pytest.raises(handshake.HandshakeRejected):
        handshake.negotiate(_offer(schemaVersions=["9.9.9"]), _build_config())


@pytest.mark.parametrize("verb", handshake.FORBIDDEN_LEDGER_OPERATIONS)
def test_handshake_refuses_every_financial_execution_verb(verb):
    with pytest.raises(handshake.HandshakeRejected) as exc:
        handshake.negotiate(_offer(capabilities=[verb]), _build_config())
    assert "never perform" in str(exc.value)


def test_supported_operations_contain_no_execution_verb():
    assert not set(handshake.SUPPORTED_LEDGER_OPERATIONS) & set(
        handshake.FORBIDDEN_LEDGER_OPERATIONS
    )


def test_handshake_offer_missing_fields_is_rejected():
    with pytest.raises(handshake.HandshakeRejected):
        handshake.negotiate({"nodeId": "x"}, _build_config())


# ---------------------------------------------------------------- orchestrator
def test_readiness_without_credentials_is_credential_or_endpoint_pending():
    cfg = _build_config()
    report = readiness.evaluate_readiness(
        cfg, publisher=_StubPublisher(), store=_StubStore(), include_network=False
    )
    assert report["productionReady"] is False
    assert report["state"] in (
        State.CREDENTIAL_PENDING.value,
        State.ENDPOINT_PENDING.value,
        State.NOT_CONFIGURED.value,
        State.DEGRADED.value,
    )
    assert report["mode"] == "READINESS_ONLY"


def test_readiness_report_carries_every_named_check():
    cfg = _build_config()
    report = readiness.evaluate_readiness(
        cfg, publisher=_StubPublisher(), store=_StubStore(), include_network=False
    )
    names = {c["check"] for c in report["checks"]}
    for required in (
        states.CONFIGURATION,
        states.ENDPOINT,
        states.DNS,
        states.NETWORK,
        states.TLS,
        states.CERTIFICATE_CHAIN,
        states.MTLS,
        states.CREDENTIALS,
        states.AUTHENTICATION,
        states.CLOCK,
        states.NODE,
        states.BANK_AGENT,
        states.VAULT,
        states.PRIMARY_LEDGER,
        states.SHADOW_LEDGER,
        states.SERVICE_BUS,
        states.LEDGER_SYNC,
        states.RECONCILIATION,
        states.MONITORING,
        states.AUDIT,
        states.DEPLOYMENT,
    ):
        assert required in names, required


def test_readiness_summary_renders_and_names_the_state():
    cfg = _build_config()
    report = readiness.evaluate_readiness(
        cfg, publisher=_StubPublisher(), store=_StubStore(), include_network=False
    )
    text = readiness.summarise(report)
    assert "FNB READINESS" in text
    assert report["state"] in text
    assert "Production" in text


def test_readiness_never_reports_production_ready_with_a_broken_store():
    cfg = _build_config(FNB_PRODUCTION_ENABLED="true")
    report = readiness.evaluate_readiness(
        cfg,
        publisher=_StubPublisher(),
        store=_StubStore(configured=False),
        include_network=False,
    )
    assert report["productionReady"] is False

"""
Tests for linked system users on mobile principals.

Covers the provisioning contract in korenet_infrastructure/services/auth.py:
- mobile users must link to an existing, active system user (fail-closed)
- mobile roles are restricted to VIEWER/OPERATOR
- token claims carry principal_type / linked_sub / tenant_id
- account expiry is enforced at login and refresh
- revocation records revoked_at and blocks auth
- auth user records persist and reload via KoreNetSqlDatabase
"""

import json
import time
from datetime import datetime, timedelta, timezone

import pytest

from korenet_infrastructure.persistence.sql_database import KoreNetSqlDatabase
from korenet_infrastructure.services.auth import (
    AuthenticationError,
    KoreNetAuth,
    Permission,
    Role,
)


@pytest.fixture()
def engine() -> KoreNetAuth:
    return KoreNetAuth(secret_key="test-secret")


@pytest.fixture()
def system_user(engine: KoreNetAuth):
    return engine.create_user(
        username="svc-settlement-ops",
        password="sys-pass-1",
        role=Role.OPERATOR,
        principal_type="system",
    )


def test_create_mobile_user_links_system_principal(engine, system_user):
    mobile = engine.create_mobile_user(
        username="mobile-bryan",
        password="pass-1234",
        email="bryan@korenet.cloud",
        role=Role.VIEWER,
        linked_system_user_id=system_user.user_id,
        tenant_id="korenet-prod",
        allowed_entities=["ent-za-001"],
        created_by="admin",
    )
    assert mobile.principal_type == "mobile"
    assert mobile.linked_system_user_id == system_user.user_id
    assert mobile.tenant_id == "korenet-prod"
    assert mobile.allowed_entities == ["ent-za-001"]
    assert mobile.device_enrollment_required is True
    assert mobile.created_by == "admin"


def test_mobile_user_requires_link(engine):
    with pytest.raises(AuthenticationError):
        engine.create_mobile_user(
            username="mobile-x",
            password="pass-1234",
            linked_system_user_id="",
        )


def test_mobile_user_rejects_unknown_link(engine):
    with pytest.raises(AuthenticationError):
        engine.create_mobile_user(
            username="mobile-x",
            password="pass-1234",
            linked_system_user_id="does-not-exist",
        )
    denied = [e for e in engine.get_events() if e.event_type == "MOBILE_USER_DENIED"]
    assert denied, "expected a MOBILE_USER_DENIED audit event"


def test_mobile_user_rejects_inactive_link(engine, system_user):
    engine.deactivate_user(system_user.user_id)
    with pytest.raises(AuthenticationError):
        engine.create_mobile_user(
            username="mobile-x",
            password="pass-1234",
            linked_system_user_id=system_user.user_id,
        )


@pytest.mark.parametrize("role", [Role.ADMIN, Role.API_CLIENT, Role.AUDITOR])
def test_mobile_user_role_allowlist(engine, system_user, role):
    with pytest.raises(AuthenticationError):
        engine.create_mobile_user(
            username=f"mobile-{role.value.lower()}",
            password="pass-1234",
            linked_system_user_id=system_user.user_id,
            role=role,
        )


def test_mobile_user_accepts_username_link(engine, system_user):
    mobile = engine.create_mobile_user(
        username="mobile-y",
        password="pass-1234",
        linked_system_user_id="svc-settlement-ops",
    )
    assert mobile.linked_system_user_id == system_user.user_id


def test_mobile_user_token_claims(engine, system_user):
    mobile = engine.create_mobile_user(
        username="mobile-claims",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
        tenant_id="tenant-9",
    )
    tokens = engine.generate_token_pair(mobile)
    payload = engine.validate_token(tokens["access_token"])
    assert payload.principal_type == "mobile"
    assert payload.linked_sub == system_user.user_id
    assert payload.tenant_id == "tenant-9"
    assert payload.device_enrollment_required is True


def test_expired_mobile_user_cannot_login(engine, system_user):
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    mobile = engine.create_mobile_user(
        username="mobile-expired",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
        expires_at=past,
    )
    with pytest.raises(AuthenticationError, match="expired"):
        engine.authenticate(mobile.username, "pass-1234")


def test_expired_mobile_user_cannot_refresh(engine, system_user):
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    mobile = engine.create_mobile_user(
        username="mobile-exp-later",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
        expires_at=future,
    )
    tokens = engine.generate_token_pair(mobile)
    mobile.expires_at = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    with pytest.raises(AuthenticationError, match="expired"):
        engine.refresh_access_token(tokens["refresh_token"])


def test_deactivation_records_revoked_at_and_blocks_login(engine, system_user):
    mobile = engine.create_mobile_user(
        username="mobile-revoke",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
    )
    assert engine.deactivate_user(mobile.user_id) is True
    assert mobile.revoked_at
    with pytest.raises(AuthenticationError):
        engine.authenticate("mobile-revoke", "pass-1234")


def test_to_dict_never_exposes_credentials(engine, system_user):
    mobile = engine.create_mobile_user(
        username="mobile-safe",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
    )
    body = json.dumps(mobile.to_dict())
    assert mobile.password_hash not in body
    assert mobile.password_salt not in body
    assert mobile.api_key not in body


def test_user_record_round_trip(engine, system_user):
    mobile = engine.create_mobile_user(
        username="mobile-record",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
        allowed_entities=["e1", "e2"],
    )
    restored = engine._users and engine.get_user(mobile.user_id)
    record = restored.to_record()
    clone = type(restored).from_record(record)
    assert clone.user_id == mobile.user_id
    assert clone.principal_type == "mobile"
    assert clone.linked_system_user_id == system_user.user_id
    assert clone.allowed_entities == ["e1", "e2"]
    assert clone.password_hash == mobile.password_hash
    assert clone.role == Role.VIEWER


def test_auth_persistence_round_trip(system_user):
    db = KoreNetSqlDatabase(database="korenet_auth_test")
    assert not db._sql_available  # volatile store in test env
    engine1 = KoreNetAuth(secret_key="s", database=db)
    engine1.create_user(
        username="persist-sys",
        password="p",
        role=Role.OPERATOR,
        principal_type="system",
    )
    sys_user = engine1.get_user_by_username("persist-sys")
    engine1.create_mobile_user(
        username="persist-mobile",
        password="p",
        linked_system_user_id=sys_user.user_id,
    )
    engine2 = KoreNetAuth(secret_key="s", database=db)
    reloaded = engine2.get_user_by_username("persist-mobile")
    assert reloaded is not None
    assert reloaded.principal_type == "mobile"
    assert reloaded.linked_system_user_id == sys_user.user_id
    assert reloaded.is_active


def test_tokens_carry_issuer_and_audience(engine, system_user):
    import base64 as _b64

    mobile = engine.create_mobile_user(
        username="mobile-claims-iss",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
    )
    tokens = engine.generate_token_pair(mobile)
    claims = json.loads(
        _b64.urlsafe_b64decode(tokens["access_token"].split(".")[1] + "==")
    )
    assert claims["iss"] == "korenet.cloud"
    assert claims["aud"] == "api.korenet.cloud"
    # .NET ZeroTrust continuous-auth requires a recent auth_time claim
    assert claims["auth_time"] == str(claims["iat"])


def test_refresh_token_survives_restart(system_user):
    db = KoreNetSqlDatabase(database="korenet_auth_test_rt")
    engine1 = KoreNetAuth(secret_key="s", database=db)
    sys_user = engine1.create_user(
        username="rt-sys", password="p", role=Role.OPERATOR, principal_type="system"
    )
    mobile = engine1.create_mobile_user(
        username="rt-mobile", password="p", linked_system_user_id=sys_user.user_id
    )
    tokens = engine1.generate_token_pair(mobile)
    engine2 = KoreNetAuth(secret_key="s", database=db)
    rotated = engine2.refresh_access_token(tokens["refresh_token"])
    assert rotated["access_token"]
    # rotated-on-engine2 token is itself refreshable on a third replica
    engine3 = KoreNetAuth(secret_key="s", database=db)
    rotated2 = engine3.refresh_access_token(rotated["refresh_token"])
    assert rotated2["access_token"]


def test_revoked_refresh_stays_revoked_across_replicas(system_user):
    db = KoreNetSqlDatabase(database="korenet_auth_test_rv")
    engine1 = KoreNetAuth(secret_key="s", database=db)
    sys_user = engine1.create_user(
        username="rv-sys", password="p", role=Role.OPERATOR, principal_type="system"
    )
    mobile = engine1.create_mobile_user(
        username="rv-mobile", password="p", linked_system_user_id=sys_user.user_id
    )
    tokens = engine1.generate_token_pair(mobile)
    engine1.revoke_token(tokens["refresh_token"])
    engine2 = KoreNetAuth(secret_key="s", database=db)
    with pytest.raises(AuthenticationError):
        engine2.refresh_access_token(tokens["refresh_token"])


def test_duplicate_username_rejected(engine, system_user):
    engine.create_mobile_user(
        username="dup-mobile",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
    )
    with pytest.raises(AuthenticationError):
        engine.create_mobile_user(
            username="dup-mobile",
            password="pass-1234",
            linked_system_user_id=system_user.user_id,
        )


def test_logout_revokes_access_and_refresh(engine, system_user):
    mobile = engine.create_mobile_user(
        username="lo-mobile",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
    )
    tokens = engine.generate_token_pair(mobile)
    assert engine.validate_token(tokens["access_token"]).sub == mobile.user_id

    assert engine.logout(tokens["access_token"], tokens["refresh_token"]) is True

    with pytest.raises(AuthenticationError):
        engine.validate_token(tokens["access_token"])
    with pytest.raises(AuthenticationError):
        engine.refresh_access_token(tokens["refresh_token"])

    events = [e.event_type for e in engine.get_events(limit=50)]
    assert "LOGOUT" in events


def test_logout_revocation_converges_across_workers():
    # A revocation on one worker must reach another via persisted auth_tokens.
    db = KoreNetSqlDatabase(database="korenet_auth_test_logout")
    engine1 = KoreNetAuth(secret_key="s", database=db)
    sys_user = engine1.create_user(
        username="lo2-sys", password="p", role=Role.OPERATOR, principal_type="system"
    )
    mobile = engine1.create_mobile_user(
        username="lo2-mobile", password="p", linked_system_user_id=sys_user.user_id
    )
    tokens = engine1.generate_token_pair(mobile)

    engine2 = KoreNetAuth(secret_key="s", database=db)
    assert engine2.validate_token(tokens["access_token"]).sub == mobile.user_id

    engine1.logout(tokens["access_token"], tokens["refresh_token"])

    # Force the other worker past its state-refresh throttle
    engine2._last_state_load = 0.0
    with pytest.raises(AuthenticationError):
        engine2.validate_token(tokens["access_token"])
    with pytest.raises(AuthenticationError):
        engine2.refresh_access_token(tokens["refresh_token"])


def test_logout_rejects_unverifiable_token(engine):
    assert engine.logout("not.a.token") is False


def test_device_enrolment_persists_and_reports_status(engine, system_user):
    mobile = engine.create_mobile_user(
        username="dev-mobile",
        password="pass-1234",
        linked_system_user_id=system_user.user_id,
        device_enrollment_required=True,
    )
    status = engine.enrollment_status(mobile.user_id)
    assert status["enrolled"] is False
    assert status["device_enrollment_required"] is True

    record = engine.enroll_device(
        mobile.user_id,
        "device-001",
        platform="android",
        public_key="PUBKEY",
        integrity_signals={"playIntegrity": "MEETS_DEVICE_INTEGRITY"},
    )
    assert record["device_id"] == "device-001"

    status = engine.enrollment_status(mobile.user_id)
    assert status["enrolled"] is True
    assert status["last_device_id"] == "device-001"
    assert status["devices"][0]["platform"] == "android"
    # Enrolment data must never leak into the public user dict
    assert "enrolled_devices" not in mobile.to_dict()

    events = [e.event_type for e in engine.get_events(limit=50)]
    assert "DEVICE_ENROLLED" in events


def test_device_enrolment_replaces_same_device_id(engine, system_user):
    mobile = engine.create_mobile_user(
        username="dev-dup",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    engine.enroll_device(mobile.user_id, "dev-a", platform="android")
    engine.enroll_device(mobile.user_id, "dev-a", platform="android")
    ids = [d["device_id"] for d in mobile.enrolled_devices]
    assert ids.count("dev-a") == 1


def test_device_enrolment_rejects_bad_ids(engine, system_user):
    mobile = engine.create_mobile_user(
        username="dev-bad", password="p", linked_system_user_id=system_user.user_id
    )
    for bad in ("", "dev ice!", "x" * 200):
        with pytest.raises(ValueError):
            engine.enroll_device(mobile.user_id, bad)


def test_device_enrolment_rejects_inactive_user(engine, system_user):
    mobile = engine.create_mobile_user(
        username="dev-inactive",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    engine.deactivate_user(mobile.user_id)
    with pytest.raises(AuthenticationError):
        engine.enroll_device(mobile.user_id, "dev-x")


def test_push_registration_dedupes_and_persists():
    db = KoreNetSqlDatabase(database="korenet_auth_test_push")
    engine = KoreNetAuth(secret_key="s", database=db)
    sys_user = engine.create_user(
        username="push-sys",
        password="p",
        role=Role.OPERATOR,
        principal_type="system",
    )
    mobile = engine.create_mobile_user(
        username="push-mobile",
        password="p",
        linked_system_user_id=sys_user.user_id,
    )
    engine.register_push_token(mobile.user_id, "dev-1", "tok-1", "android")
    engine.register_push_token(mobile.user_id, "dev-1", "tok-1", "android")
    toks = [r["token"] for r in mobile.push_registrations]
    assert toks.count("tok-1") == 1
    assert "push_registrations" not in mobile.to_dict()

    events = [e.event_type for e in engine.get_events(limit=50)]
    assert "PUSH_TOKEN_REGISTERED" in events

    # Persistence round-trip: a fresh engine over the same DB must see the registration
    engine2 = KoreNetAuth(secret_key="s", database=db)
    reloaded = engine2.get_user(mobile.user_id)
    assert reloaded.push_registrations[0]["token"] == "tok-1"


def test_push_registration_rejects_empty_token(engine, system_user):
    mobile = engine.create_mobile_user(
        username="push-bad",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    with pytest.raises(ValueError):
        engine.register_push_token(mobile.user_id, "dev-1", "")


def _sign(key: str, payload: str) -> str:
    import base64 as b64
    import hashlib as hl
    import hmac as hm

    return b64.b64encode(
        hm.new(key.encode(), payload.encode(), hl.sha256).digest()
    ).decode()


def test_enrolment_issues_device_lick_key(engine, system_user):
    mobile = engine.create_mobile_user(
        username="lick-mobile",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    record = engine.enroll_device(mobile.user_id, "dev-1", platform="android")
    assert record["lick_key"]
    assert record["lick_key_id"].endswith("dev-1")

    # Status exposes the key id but never the key material
    status = engine.enrollment_status(mobile.user_id)
    dev = status["devices"][0]
    assert dev["lick_key_id"] == record["lick_key_id"]
    assert dev["has_lick_key"] is True
    assert "lick_key" not in dev


def test_device_signature_verifies(engine, system_user):
    mobile = engine.create_mobile_user(
        username="sig-mobile",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    rec = engine.enroll_device(mobile.user_id, "dev-1")
    ts = str(int(time.time()))
    payload = f"POST:devices/enroll:corr-1:{ts}:nonce-1"
    sig = _sign(rec["lick_key"], payload)
    assert (
        engine.verify_device_signature(
            mobile.user_id, "POST", "devices/enroll", "corr-1", ts, "nonce-1", sig
        )
        is True
    )


def test_device_signature_rejects_wrong_key_and_replay(engine, system_user):
    mobile = engine.create_mobile_user(
        username="sig-bad",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    rec = engine.enroll_device(mobile.user_id, "dev-1")
    ts = str(int(time.time()))
    payload = f"POST:x:c:{ts}:n1"

    assert (
        engine.verify_device_signature(
            mobile.user_id,
            "POST",
            "x",
            "c",
            ts,
            "n1",
            _sign("wrong-key", payload),
        )
        is False
    )

    good = _sign(rec["lick_key"], payload)
    assert (
        engine.verify_device_signature(mobile.user_id, "POST", "x", "c", ts, "n1", good)
        is True
    )
    # Replay: same nonce must be rejected
    assert (
        engine.verify_device_signature(mobile.user_id, "POST", "x", "c", ts, "n1", good)
        is False
    )


def test_device_signature_rejects_stale_timestamp(engine, system_user):
    mobile = engine.create_mobile_user(
        username="sig-stale",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    rec = engine.enroll_device(mobile.user_id, "dev-1")
    stale_ts = str(int(time.time()) - 3600)
    payload = f"GET:x:c:{stale_ts}:n9"
    assert (
        engine.verify_device_signature(
            mobile.user_id,
            "GET",
            "x",
            "c",
            stale_ts,
            "n9",
            _sign(rec["lick_key"], payload),
        )
        is False
    )


def test_reenrolment_rotates_lick_key(engine, system_user):
    mobile = engine.create_mobile_user(
        username="rot-mobile",
        password="p",
        linked_system_user_id=system_user.user_id,
    )
    first = engine.enroll_device(mobile.user_id, "dev-1")
    second = engine.enroll_device(mobile.user_id, "dev-1")
    assert first["lick_key"] != second["lick_key"]

    # Old key must no longer verify
    ts = str(int(time.time()))
    payload = f"POST:x:c:{ts}:nr"
    assert (
        engine.verify_device_signature(
            mobile.user_id,
            "POST",
            "x",
            "c",
            ts,
            "nr",
            _sign(first["lick_key"], payload),
        )
        is False
    )

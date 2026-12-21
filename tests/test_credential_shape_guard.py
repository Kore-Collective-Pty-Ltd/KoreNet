"""Tests for the G-P0-010 credential-shape guard.

Covers ``korenet_infrastructure.banking_rails.credential_guard`` plus its two
choke-point integrations: ``_hydrate_secret_files`` (Key Vault CSI mounts)
and ``_resolve_bank_credentials`` (per-bank env injection in the dispatcher).

Fail-closed contract under test: an invalid credential is treated exactly
like ``REPLACE_ME`` — unset, logged by env-name + rule-name only (never the
value), and one bank's bad credential set never affects sibling banks.
"""

import logging

import pytest

from korenet_infrastructure.banking_rails import credential_guard
from korenet_infrastructure.banking_rails.credential_guard import (
    credential_shape_rejection,
    identical_credential_pairs,
    is_credential_env,
    scrub_credential_env,
)
from korenet_infrastructure.banking_rails.ledger_puller import _hydrate_secret_files
from korenet_infrastructure.banking_rails.rail_dispatcher import (
    _resolve_bank_credentials,
)


# ─── unit: is_credential_env / credential_shape_rejection ────────────────────


@pytest.mark.parametrize(
    "name,expected",
    [
        ("FNB_CLIENT_ID", True),
        ("FNB_CLIENT_SECRET", True),
        ("CAPITEC_BUSINESS_CLIENT_SECRET", True),
        ("STANDARD_BANK_OPEN_BANKING_API_KEY", True),
        ("CSOB_SK_EBICS_KEYSTORE_PASSWORD", True),
        ("X_OPERATOR_APPROVAL_SECRET", True),
        ("FNB_SFTP_PORT", False),
        ("FNB_SFTP_HOST", False),
        ("STANDARD_BANK_ACCOUNT_NUMBER", False),
        ("SBZAZAJJ_BIC", False),
        ("FNB_AUTH_URL", False),
        ("FNB_TOKEN_URL", False),
        ("X_HOST_KEY_SHA256", False),
    ],
)
def test_is_credential_env_classification(name, expected):
    assert is_credential_env(name) is expected


@pytest.mark.parametrize(
    "value,rule",
    [
        ("REPLACE_ME", "placeholder_literal"),
        ("replace_me", "placeholder_literal"),
        ("PENDING", "placeholder_literal"),
        ("PENDING_BANK_SUPPLIED", "placeholder_literal"),
        ("CHANGEME", "placeholder_literal"),
        ("CHANGE-ME", "placeholder_literal"),
        ("TBD", "placeholder_literal"),
        ("TODO", "placeholder_literal"),
        ("XXX", "placeholder_literal"),
        ("PLACEHOLDER", "placeholder_literal"),
        ("your-client-id-here", "placeholder_prefix"),
        ("YOUR_API_KEY", "placeholder_prefix"),
        ("example-secret-value", "placeholder_prefix"),
        ("<client-secret>", "placeholder_angle_brackets"),
        ("abc", "too_short"),
        ("Ab1!", "too_short"),
        ("aaaaaaaa", "repeated_characters"),
        ("00000000", "repeated_characters"),
        ("", "empty_value"),
        (None, "empty_value"),
        ("   ", "empty_value"),
    ],
)
def test_credential_shape_rejection_rules(value, rule):
    assert credential_shape_rejection("FNB_CLIENT_SECRET", value) == rule


@pytest.mark.parametrize(
    "value",
    [
        "f7d2a9c4e1b8",  # 12-char distinct pair member
        "KoreNet-FNB-Prod-2026!",
        "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "Zm9vYmFyYmF6cXV4MTIzNDU2Nzg5",  # base64-ish, distinct chars
    ],
)
def test_credential_shape_accepts_realistic_values(value):
    assert credential_shape_rejection("FNB_CLIENT_ID", value) is None


def test_identical_pairs_detected_per_base():
    env = {
        "FNB_CLIENT_ID": "SameValue123",
        "FNB_CLIENT_SECRET": "  SameValue123  ",  # trim-equal
        "FNB_API_KEY": "DifferentKey99",
        "ABSA_CLIENT_ID": "SameValue123",  # different base — not a pair
        "ABSA_CLIENT_SECRET": "OtherSecret1",
        "NOT_A_CREDENTIAL": "SameValue123",
    }
    pairs = identical_credential_pairs(env)
    assert ("FNB_CLIENT_ID", "FNB_CLIENT_SECRET") in pairs
    assert len(pairs) == 1


def test_identical_pairs_ignores_empty_values():
    env = {"FNB_CLIENT_ID": "", "FNB_CLIENT_SECRET": "   "}
    assert identical_credential_pairs(env) == []


# ─── scrub_credential_env ────────────────────────────────────────────────────


def test_scrub_pops_invalid_and_keeps_valid():
    env = {
        "FNB_CLIENT_ID": "REPLACE_ME",
        "FNB_CLIENT_SECRET": "real-secret-value-9",
        "ABSA_CLIENT_ID": "ab",  # too short
        "ABSA_CLIENT_SECRET": "ab",
        "CAPITEC_CLIENT_ID": "pair-value-123",
        "CAPITEC_CLIENT_SECRET": "pair-value-123",  # identical pair
        "NEDBANK_CLIENT_ID": "valid-id-12345",
        "NEDBANK_SFTP_PORT": "22",  # not credential-shaped — untouched
    }
    rejected = scrub_credential_env(env, scope="unit-test")
    rules = dict(rejected)
    assert rules["FNB_CLIENT_ID"] == "placeholder_literal"
    assert rules["ABSA_CLIENT_ID"] == "too_short"
    assert rules["CAPITEC_CLIENT_ID"] == "identical_credential_values"
    assert rules["CAPITEC_CLIENT_SECRET"] == "identical_credential_values"
    # invalid creds are gone (unset), valid ones survive
    assert "FNB_CLIENT_ID" not in env
    assert "ABSA_CLIENT_ID" not in env
    assert "CAPITEC_CLIENT_ID" not in env
    assert "CAPITEC_CLIENT_SECRET" not in env
    assert env["FNB_CLIENT_SECRET"] == "real-secret-value-9"
    assert env["NEDBANK_CLIENT_ID"] == "valid-id-12345"
    assert env["NEDBANK_SFTP_PORT"] == "22"


def test_scrub_never_logs_values(caplog):
    secret_value = "Sup3rSecretPair!"
    env = {
        "FNB_CLIENT_ID": secret_value,
        "FNB_CLIENT_SECRET": secret_value,
    }
    with caplog.at_level(logging.WARNING, logger="KoreNet.BankingRails.CredentialGuard"):
        scrub_credential_env(env, scope="unit-test")
    assert secret_value not in caplog.text
    assert "FNB_CLIENT_ID" in caplog.text
    assert "identical_credential_values" in caplog.text


def test_scrub_only_prefixes_scopes_removals():
    env = {
        "FNB_CLIENT_ID": "pair-value-123",
        "FNB_CLIENT_SECRET": "pair-value-123",
        "ABSA_CLIENT_ID": "pair-value-123",
        "ABSA_CLIENT_SECRET": "pair-value-123",
    }
    rejected = scrub_credential_env(env, scope="unit-test", only_prefixes=["FNB"])
    names = {n for n, _ in rejected}
    assert names == {"FNB_CLIENT_ID", "FNB_CLIENT_SECRET"}
    assert "FNB_CLIENT_ID" not in env
    # ABSA pair shares values but is out of scope — untouched here
    assert env["ABSA_CLIENT_ID"] == "pair-value-123"
    assert env["ABSA_CLIENT_SECRET"] == "pair-value-123"


def test_scrub_partial_pair_is_honest():
    # Only one side provisioned — nothing to compare, nothing rejected.
    env = {"FNB_CLIENT_ID": "only-the-id-123"}
    assert scrub_credential_env(env, scope="unit-test") == []
    assert env["FNB_CLIENT_ID"] == "only-the-id-123"


# ─── integration: _hydrate_secret_files ──────────────────────────────────────


@pytest.fixture
def clean_env(monkeypatch):
    for key in list(__import__("os").environ):
        if credential_guard.is_credential_env(key):
            monkeypatch.delenv(key, raising=False)


def _write_secret(directory, name, value):
    path = __import__("pathlib").Path(directory) / name
    path.write_text(value, encoding="utf-8")


def test_hydrate_rejects_identical_id_secret_pair(tmp_path, monkeypatch, clean_env):
    _write_secret(tmp_path, "FNB_CLIENT_ID", "Def3ct0rValue!")
    _write_secret(tmp_path, "FNB_CLIENT_SECRET", "Def3ct0rValue!")
    hydrated = _hydrate_secret_files(directory=str(tmp_path))
    import os

    assert "FNB_CLIENT_ID" not in hydrated
    assert "FNB_CLIENT_SECRET" not in hydrated
    assert "FNB_CLIENT_ID" not in os.environ
    assert "FNB_CLIENT_SECRET" not in os.environ


def test_hydrate_rejects_placeholder_and_short(tmp_path, monkeypatch, clean_env):
    _write_secret(tmp_path, "CAPITEC_CLIENT_ID", "REPLACE_ME")
    _write_secret(tmp_path, "CAPITEC_CLIENT_SECRET", "short7")
    hydrated = _hydrate_secret_files(directory=str(tmp_path))
    import os

    assert "CAPITEC_CLIENT_ID" not in hydrated
    assert "CAPITEC_CLIENT_SECRET" not in hydrated
    assert "CAPITEC_CLIENT_ID" not in os.environ
    assert "CAPITEC_CLIENT_SECRET" not in os.environ


def test_hydrate_accepts_valid_distinct_pair(tmp_path, monkeypatch, clean_env):
    _write_secret(tmp_path, "ABSA_CLIENT_ID", "absa-client-id-01")
    _write_secret(tmp_path, "ABSA_CLIENT_SECRET", "absa-secret-xyz-99")
    hydrated = _hydrate_secret_files(directory=str(tmp_path))
    import os

    assert "ABSA_CLIENT_ID" in hydrated
    assert "ABSA_CLIENT_SECRET" in hydrated
    assert os.environ["ABSA_CLIENT_ID"] == "absa-client-id-01"
    assert os.environ["ABSA_CLIENT_SECRET"] == "absa-secret-xyz-99"


def test_hydrate_one_sided_pair_passes(tmp_path, monkeypatch, clean_env):
    _write_secret(tmp_path, "NEDBANK_CLIENT_ID", "nedbank-id-12345")
    hydrated = _hydrate_secret_files(directory=str(tmp_path))
    import os

    assert "NEDBANK_CLIENT_ID" in hydrated
    assert os.environ["NEDBANK_CLIENT_ID"] == "nedbank-id-12345"


def test_hydrate_bad_bank_does_not_crash_sibling(tmp_path, monkeypatch, clean_env):
    # FNB pair identical (the recorded defect); ABSA pair valid.
    _write_secret(tmp_path, "FNB_CLIENT_ID", "SamePlaceholder")
    _write_secret(tmp_path, "FNB_CLIENT_SECRET", "SamePlaceholder")
    _write_secret(tmp_path, "ABSA_CLIENT_ID", "absa-good-id-001")
    _write_secret(tmp_path, "ABSA_CLIENT_SECRET", "absa-good-secret-002")
    hydrated = _hydrate_secret_files(directory=str(tmp_path))
    import os

    assert "FNB_CLIENT_ID" not in hydrated
    assert "FNB_CLIENT_SECRET" not in hydrated
    assert "ABSA_CLIENT_ID" in hydrated
    assert "ABSA_CLIENT_SECRET" in hydrated
    assert os.environ["ABSA_CLIENT_ID"] == "absa-good-id-001"


# ─── integration: _resolve_bank_credentials ──────────────────────────────────


@pytest.fixture
def dispatcher_env(monkeypatch):
    for key in (
        "FNB_CLIENT_ID",
        "FNB_CLIENT_SECRET",
        "CAPITEC_CLIENT_ID",
        "CAPITEC_CLIENT_SECRET",
        "ABSA_CLIENT_ID",
        "ABSA_CLIENT_SECRET",
        "STANDARD_BANK_CLIENT_ID",
        "STANDARD_BANK_CLIENT_SECRET",
        "STANDARD_BANK_OPEN_BANKING_CLIENT_ID",
        "STANDARD_BANK_OPEN_BANKING_CLIENT_SECRET",
    ):
        monkeypatch.delenv(key, raising=False)


def test_resolve_rejects_identical_fnb_pair(dispatcher_env, monkeypatch):
    monkeypatch.setenv("FNB_CLIENT_ID", "FNBid!ent1cal")
    monkeypatch.setenv("FNB_CLIENT_SECRET", "FNBid!ent1cal")
    creds = _resolve_bank_credentials("FIRNZAJJ", {})
    # per-bank overrides must NOT be injected; base had none
    assert creds.get("client_id") != "FNBid!ent1cal"
    assert creds.get("client_secret") != "FNBid!ent1cal"
    # env vars marked unset so direct-reading connectors also fail closed
    import os

    assert "FNB_CLIENT_ID" not in os.environ
    assert "FNB_CLIENT_SECRET" not in os.environ


def test_resolve_rejects_placeholder_secret(dispatcher_env, monkeypatch):
    monkeypatch.setenv("CAPITEC_CLIENT_ID", "capitec-real-id-1")
    monkeypatch.setenv("CAPITEC_CLIENT_SECRET", "CHANGE-ME")
    creds = _resolve_bank_credentials("CABLZAJJ", {})
    assert creds.get("client_secret") != "CHANGE-ME"
    import os

    assert "CAPITEC_CLIENT_SECRET" not in os.environ
    # valid sibling id survives
    assert os.environ["CAPITEC_CLIENT_ID"] == "capitec-real-id-1"
    assert creds.get("client_id") == "capitec-real-id-1"


def test_resolve_valid_pair_passes(dispatcher_env, monkeypatch):
    monkeypatch.setenv("ABSA_CLIENT_ID", "absa-distinct-id-7")
    monkeypatch.setenv("ABSA_CLIENT_SECRET", "absa-distinct-secret-8")
    creds = _resolve_bank_credentials("ABSAZAJJ", {})
    assert creds["client_id"] == "absa-distinct-id-7"
    assert creds["client_secret"] == "absa-distinct-secret-8"


def test_resolve_one_sided_pair_passes(dispatcher_env, monkeypatch):
    monkeypatch.setenv("STANDARD_BANK_CLIENT_ID", "sb-open-banking-id-42")
    creds = _resolve_bank_credentials("SBZAZAJJ", {})
    assert creds["client_id"] == "sb-open-banking-id-42"
    assert "client_secret" not in creds or creds.get("client_secret") is None


def test_resolve_bad_bank_does_not_crash_sibling(dispatcher_env, monkeypatch):
    # Standard Bank Open Banking identical pair (recorded defect) alongside a
    # healthy Capitec pair — resolving one must not affect the other.
    monkeypatch.setenv("STANDARD_BANK_OPEN_BANKING_CLIENT_ID", "IdenticalPlh1")
    monkeypatch.setenv("STANDARD_BANK_OPEN_BANKING_CLIENT_SECRET", "IdenticalPlh1")
    monkeypatch.setenv("CAPITEC_CLIENT_ID", "capitec-good-id-01")
    monkeypatch.setenv("CAPITEC_CLIENT_SECRET", "capitec-good-secret-02")

    sb_creds = _resolve_bank_credentials("SBZAZAJJ", {})
    cap_creds = _resolve_bank_credentials("CABLZAJJ", {})

    assert sb_creds.get("client_id") != "IdenticalPlh1"
    assert sb_creds.get("client_secret") != "IdenticalPlh1"
    assert cap_creds["client_id"] == "capitec-good-id-01"
    assert cap_creds["client_secret"] == "capitec-good-secret-02"


def test_resolve_short_value_rejected(dispatcher_env, monkeypatch):
    monkeypatch.setenv("FNB_CLIENT_ID", "toolongcheck-id-1")
    monkeypatch.setenv("FNB_CLIENT_SECRET", "tiny")
    creds = _resolve_bank_credentials("FIRNZAJJ", {})
    assert creds.get("client_secret") != "tiny"
    import os

    assert "FNB_CLIENT_SECRET" not in os.environ

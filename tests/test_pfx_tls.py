import base64
import datetime
import os
import subprocess
import sys
import tempfile
from datetime import timezone
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
from cryptography import x509

# Use cryptography to create a PKCS#12 blob for tests (safer across environments)
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from OpenSSL import crypto

from Scripts.mt199_sender import (
    extract_pfx_to_pems_from_bytes,
    extract_pfx_to_pems_from_file,
    send_mt199,
)


def create_temp_pfx(password: bytes = b"pass") -> bytes:
    # generate RSA key
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    # build a self-signed certificate
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, "test.local"),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(
            datetime.datetime.now(timezone.utc) - datetime.timedelta(days=1)
        )
        .not_valid_after(
            datetime.datetime.now(timezone.utc) + datetime.timedelta(days=3650)
        )
        .sign(key, hashes.SHA256())
    )

    pfx = pkcs12.serialize_key_and_certificates(
        name=b"test",
        key=key,
        cert=cert,
        cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(password),
    )
    return pfx


def test_extract_pfx_to_pems_roundtrip(tmp_path):
    pfx_bytes = create_temp_pfx(password=b"testpass")
    cert_path, key_path = extract_pfx_to_pems_from_bytes(pfx_bytes, "testpass")

    try:
        assert os.path.exists(cert_path)
        assert os.path.exists(key_path)
        with open(cert_path, "rb") as f:
            data = f.read()
            assert b"BEGIN CERTIFICATE" in data
        with open(key_path, "rb") as f:
            data = f.read()
            assert b"BEGIN PRIVATE KEY" in data or b"BEGIN RSA PRIVATE KEY" in data
    finally:
        os.remove(cert_path)
        os.remove(key_path)


def test_send_mt199_uses_client_cert(monkeypatch, tmp_path):
    # simple test that send_mt199 passes the cert tuple into requests.post
    mt = "KoreID: K-1\nAmount: 1 USD"
    txid = "K-1"
    fake_cert = ("/tmp/cert.pem", "/tmp/key.pem")
    # Keep the durable idempotency guard active, but isolate its ledger. The
    # repository ledger is operational state; a unit test must neither read nor
    # mutate it.
    monkeypatch.setenv(
        "KORENET_PAYMENT_IDEMPOTENCY_PATH",
        str(tmp_path / "payment-idempotency.jsonl"),
    )
    monkeypatch.setenv(
        "KORENET_SCRIPT_DECISION_LOG_PATH",
        str(tmp_path / "script-payment-decisions.jsonl"),
    )
    monkeypatch.setattr("Scripts.mt199_sender._PAYMENT_GUARD", None)

    class FakeResp:
        status_code = 200
        text = "ok"

    with patch("requests.post") as mock_post:
        mock_post.return_value = FakeResp()
        success, body = send_mt199(mt, txid, client_cert=fake_cert, verify=True)
        assert success is True
        mock_post.assert_called()
        # last call kwargs
        _, kwargs = mock_post.call_args
        assert kwargs.get("cert") == fake_cert
        assert kwargs.get("verify") is True


def test_pfx_helpers_import_without_credentials_or_directory_creation(tmp_path):
    script = Path(__file__).resolve().parents[1] / "Scripts" / "mt199_sender.py"
    environment = {
        key: value for key, value in os.environ.items() if key != "PFX_PASSWORD"
    }
    for name in ("SIGNED_FOLDER", "MT199_OUTPUT", "LOG_FOLDER"):
        environment[name] = str(tmp_path / name.lower())
    code = (
        "import importlib.util,sys; "
        "spec=importlib.util.spec_from_file_location('pfx_import_probe',sys.argv[1]); "
        "module=importlib.util.module_from_spec(spec); "
        "spec.loader.exec_module(module); "
        "assert module.PFX_PASSWORD is None; "
        "assert callable(module.extract_pfx_to_pems_from_bytes)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(script)],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert all(
        not Path(environment[name]).exists()
        for name in ("SIGNED_FOLDER", "MT199_OUTPUT", "LOG_FOLDER")
    )


def test_sender_cli_requires_password_before_processing(monkeypatch):
    from Scripts import mt199_sender

    monkeypatch.setattr(mt199_sender, "PFX_PASSWORD", None)
    monkeypatch.setattr(sys, "argv", ["mt199_sender.py", "--dry-run"])
    with pytest.raises(SystemExit) as error:
        mt199_sender._parse_args()
    assert error.value.code == 2


def test_sender_cli_accepts_explicit_password_without_environment(monkeypatch):
    from Scripts import mt199_sender

    monkeypatch.setattr(mt199_sender, "PFX_PASSWORD", None)
    monkeypatch.setattr(
        sys, "argv", ["mt199_sender.py", "--pfx-password", "synthetic-test"]
    )
    assert mt199_sender._parse_args().pfx_password == "synthetic-test"


def test_sender_cli_accepts_vault_password_reference_without_environment(monkeypatch):
    from Scripts import mt199_sender

    monkeypatch.setattr(mt199_sender, "PFX_PASSWORD", None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "mt199_sender.py",
            "--keyvault-name",
            "synthetic-vault",
            "--pfx-password-secret",
            "synthetic-password-reference",
        ],
    )
    args = mt199_sender._parse_args()
    assert args.pfx_password is None
    assert args.pfx_password_secret == "synthetic-password-reference"


def test_sender_cli_refuses_password_reference_without_vault(monkeypatch):
    from Scripts import mt199_sender

    monkeypatch.setattr(mt199_sender, "PFX_PASSWORD", None)
    monkeypatch.setattr(
        sys, "argv", ["mt199_sender.py", "--pfx-password-secret", "synthetic-reference"]
    )
    with pytest.raises(SystemExit) as error:
        mt199_sender._parse_args()
    assert error.value.code == 2

import base64
import datetime
from datetime import timezone
import os
import tempfile
from unittest.mock import patch

import requests
from cryptography import x509

# Use cryptography to create a PKCS#12 blob for tests (safer across environments)
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from OpenSSL import crypto

from scripts.mt199_sender import (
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
        .not_valid_before(datetime.datetime.now(timezone.utc) - datetime.timedelta(days=1))
        .not_valid_after(datetime.datetime.now(timezone.utc) + datetime.timedelta(days=3650))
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


def test_send_mt199_uses_client_cert(monkeypatch):
    # simple test that send_mt199 passes the cert tuple into requests.post
    mt = "KoreID: K-1\nAmount: 1 USD"
    txid = "K-1"
    fake_cert = ("/tmp/cert.pem", "/tmp/key.pem")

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

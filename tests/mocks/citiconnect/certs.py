"""Self-signed CA + server cert + client cert generator for the mock.

NOT FOR PRODUCTION. Generates short-lived self-signed material for use
by the mock CitiConnect server during pytest runs. Nothing is committed.
"""

from __future__ import annotations

import datetime as _dt
import ipaddress
from dataclasses import dataclass
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

_MOCK_SUBJECT_PREFIX = "MOCK-CITICONNECT-DO-NOT-DEPLOY"


@dataclass(frozen=True)
class MockCertBundle:
    """Paths to files generated for the mock mTLS handshake."""

    ca_cert: Path
    server_cert: Path
    server_key: Path
    client_cert: Path
    client_key: Path


def _make_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _name(common_name: str) -> x509.Name:
    return x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, _MOCK_SUBJECT_PREFIX),
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        ]
    )


def _write_pem(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    try:
        path.chmod(0o600)
    except OSError:
        # Windows / non-POSIX filesystems may not support chmod; harmless.
        pass


def generate_mock_mtls_bundle(out_dir: Path) -> MockCertBundle:
    """Generate a self-signed CA and a server/client leaf signed by it.

    All files are written under ``out_dir`` and named with the
    ``mock-citiconnect-`` prefix so they're easy to spot if they leak.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    now = _dt.datetime.now(_dt.timezone.utc)
    not_after = now + _dt.timedelta(hours=2)

    # --- CA --------------------------------------------------------------
    ca_key = _make_key()
    ca_subject = _name(f"{_MOCK_SUBJECT_PREFIX}-CA")
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_subject)
        .issuer_name(ca_subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - _dt.timedelta(minutes=5))
        .not_valid_after(not_after)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_cert_sign=True,
                crl_sign=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(ca_key, hashes.SHA256())
    )
    ca_cert_path = out_dir / "mock-citiconnect-ca.pem"
    _write_pem(ca_cert_path, ca_cert.public_bytes(serialization.Encoding.PEM))

    def _leaf(common_name: str, server: bool) -> tuple[Path, Path]:
        leaf_key = _make_key()
        builder = (
            x509.CertificateBuilder()
            .subject_name(_name(common_name))
            .issuer_name(ca_subject)
            .public_key(leaf_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - _dt.timedelta(minutes=5))
            .not_valid_after(not_after)
            .add_extension(
                x509.BasicConstraints(ca=False, path_length=None),
                critical=True,
            )
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(leaf_key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
                critical=False,
            )
        )
        if server:
            san = x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.DNSName("mock-citiconnect"),
                    x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                    x509.IPAddress(ipaddress.IPv6Address("::1")),
                ]
            )
            builder = builder.add_extension(san, critical=False)
            builder = builder.add_extension(
                x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
                critical=False,
            )
        else:
            builder = builder.add_extension(
                x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.CLIENT_AUTH]),
                critical=False,
            )
        cert = builder.sign(ca_key, hashes.SHA256())

        cert_path = out_dir / f"mock-citiconnect-{common_name}.pem"
        key_path = out_dir / f"mock-citiconnect-{common_name}.key"
        _write_pem(cert_path, cert.public_bytes(serialization.Encoding.PEM))
        _write_pem(
            key_path,
            leaf_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            ),
        )
        return cert_path, key_path

    server_cert, server_key = _leaf("server", server=True)
    client_cert, client_key = _leaf("client", server=False)

    return MockCertBundle(
        ca_cert=ca_cert_path,
        server_cert=server_cert,
        server_key=server_key,
        client_cert=client_cert,
        client_key=client_key,
    )

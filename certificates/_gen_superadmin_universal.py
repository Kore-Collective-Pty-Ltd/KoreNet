"""Generate a Superadmin-Universal mTLS client CA + leaf client certificate.

The CA cert is appended to the cluster mTLS trust bundle (ca.crt) so the leaf
(presented by the operator) is accepted by the zero-trust ingresses. The leaf
carries the clientAuth EKU and a superadmin identity in CN/SAN.

Outputs (in this directory):
  superadmin-universal-ca.crt      - CA cert (TRUST THIS in ca.crt)
  superadmin-universal-ca.key      - CA private key (keep offline)
  superadmin-universal-client.crt  - operator client leaf
  superadmin-universal-client.key  - operator client private key
  superadmin-universal-client.pem  - leaf + CA chain
"""

from __future__ import annotations

import datetime
import pathlib

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

HERE = pathlib.Path(__file__).resolve().parent
NOW = datetime.datetime.now(datetime.timezone.utc)
TEN_YEARS = NOW + datetime.timedelta(days=3650)


def _write(name: str, data: bytes) -> None:
    p = HERE / name
    p.write_bytes(data)
    print("wrote", p)


# --- Superadmin-Universal CA (self-signed, CA:TRUE) ---
ca_key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
ca_name = x509.Name(
    [
        x509.NameAttribute(NameOID.COUNTRY_NAME, "ZA"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Kore Collective"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Sovereign Superadmin Supreme"),
        x509.NameAttribute(NameOID.COMMON_NAME, "KoreNet Superadmin Supreme Universal CA"),
    ]
)
ca_cert = (
    x509.CertificateBuilder()
    .subject_name(ca_name)
    .issuer_name(ca_name)
    .public_key(ca_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(NOW - datetime.timedelta(minutes=5))
    .not_valid_after(TEN_YEARS)
    .add_extension(x509.BasicConstraints(ca=True, path_length=1), critical=True)
    .add_extension(
        x509.KeyUsage(
            digital_signature=True,
            key_cert_sign=True,
            crl_sign=True,
            key_encipherment=False,
            content_commitment=False,
            data_encipherment=False,
            key_agreement=False,
            encipher_only=False,
            decipher_only=False,
        ),
        critical=True,
    )
    .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
    .sign(ca_key, hashes.SHA256())
)

# --- Superadmin-Universal client leaf (clientAuth EKU), signed by the CA ---
leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
leaf_name = x509.Name(
    [
        x509.NameAttribute(NameOID.COUNTRY_NAME, "ZA"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Kore Collective"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Sovereign Superadmin Supreme"),
        x509.NameAttribute(NameOID.COMMON_NAME, "superadmin-supreme-universal"),
    ]
)
leaf_cert = (
    x509.CertificateBuilder()
    .subject_name(leaf_name)
    .issuer_name(ca_name)
    .public_key(leaf_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(NOW - datetime.timedelta(minutes=5))
    .not_valid_after(TEN_YEARS)
    .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
    .add_extension(
        x509.KeyUsage(
            digital_signature=True,
            key_encipherment=True,
            content_commitment=False,
            data_encipherment=False,
            key_agreement=False,
            key_cert_sign=False,
            crl_sign=False,
            encipher_only=False,
            decipher_only=False,
        ),
        critical=True,
    )
    .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
    .add_extension(
        x509.SubjectAlternativeName(
            [
                x509.DNSName("superadmin-supreme-universal.korenet.cloud"),
                x509.RFC822Name("superadmin@korenet.cloud"),
            ]
        ),
        critical=False,
    )
    .add_extension(x509.SubjectKeyIdentifier.from_public_key(leaf_key.public_key()), critical=False)
    .sign(ca_key, hashes.SHA256())
)

PEM = serialization.Encoding.PEM
NOENC = serialization.NoEncryption()
PKCS8 = serialization.PrivateFormat.PKCS8

_write("superadmin-universal-ca.crt", ca_cert.public_bytes(PEM))
_write("superadmin-universal-ca.key", ca_key.private_bytes(PEM, PKCS8, NOENC))
_write("superadmin-universal-client.crt", leaf_cert.public_bytes(PEM))
_write("superadmin-universal-client.key", leaf_key.private_bytes(PEM, PKCS8, NOENC))
_write(
    "superadmin-universal-client.pem",
    leaf_cert.public_bytes(PEM) + ca_cert.public_bytes(PEM),
)

print("CA subject  =", ca_cert.subject.rfc4514_string())
print("leaf subject=", leaf_cert.subject.rfc4514_string())
print("not_after   =", leaf_cert.not_valid_after_utc)

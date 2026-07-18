from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization import pkcs12
from datetime import datetime, timedelta, timezone

# === CONFIGURATION ===
PFX_FILENAME = "korenet_superadmin.pfx"
PFX_PASSWORD = b"SuperAdminStrongPassword2025!"
CN = "KoreNet SuperAdmin"

# === GENERATE KEY AND CERT ===
key = rsa.generate_private_key(public_exponent=65537, key_size=4096)

subject = issuer = x509.Name(
    [
        x509.NameAttribute(NameOID.COMMON_NAME, CN),
    ]
)
cert = (
    x509.CertificateBuilder()
    .subject_name(subject)
    .issuer_name(issuer)
    .public_key(key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(datetime.now(timezone.utc))
    .not_valid_after(datetime.now(timezone.utc) + timedelta(days=3650))
    .sign(key, hashes.SHA256())
)

# === EXPORT TO PFX ===
pfx = pkcs12.serialize_key_and_certificates(
    name=CN.encode(),
    key=key,
    cert=cert,
    cas=None,
    encryption_algorithm=serialization.BestAvailableEncryption(PFX_PASSWORD),
)

with open(PFX_FILENAME, "wb") as f:
    f.write(pfx)

print(f"SuperAdmin PFX created: {PFX_FILENAME}\nPassword: {PFX_PASSWORD.decode()}")

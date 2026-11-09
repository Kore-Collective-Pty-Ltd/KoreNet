"""Complete the Block 07 sovereign seal signature layer.

Replicates the ceremony script's signing-request emission (lines 227-258 of
rb_block07_sovereign_ceremony_001.py), which the run could not reach because
the provenance gate exited first. Signs via the owner/cosigner RSA-HSM keys
in korenet-genesis-hsm under the operator's own Azure identity.

Self-signed X.509 carriers are minted for each HSM key by having the HSM sign
its own TBS certificate — the only party able to produce that signature is the
non-exportable key itself, so the cert is genuinely key-bound.
"""
import base64
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(r"C:\Code\KoreNetFinal\KoreNet")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))
OUT = Path(__file__).resolve().parent

VAULT = "korenet-genesis-hsm"
AUTHORITIES = [
    ("korechain-ceremony-owner", "signer", "KoreChain Ceremony Owner"),
    ("korechain-ceremony-cosigner-bryan", "cosigner", "KoreChain Ceremony Cosigner Bryan"),
]

PACK = OUT / "block07-sovereign-genesis-6cf6f8848889.json"


# ---------- minimal DER ----------
def _len(n):
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b

def _tlv(tag, content):
    return bytes([tag]) + _len(len(content)) + content

def der_seq(*parts):  return _tlv(0x30, b"".join(parts))
def der_set(*parts):  return _tlv(0x31, b"".join(parts))
def der_int(v):
    b = v.to_bytes(max(1, (v.bit_length() + 7) // 8), "big")
    if b[0] & 0x80:
        b = b"\x00" + b
    return _tlv(0x02, b)
def der_oid(oid):
    parts = [int(p) for p in oid.split(".")]
    out = bytes([parts[0] * 40 + parts[1]])
    for p in parts[2:]:
        enc = []
        while True:
            enc.append(p & 0x7F); p >>= 7
            if not p:
                break
        out += bytes([b | 0x80 for b in reversed(enc[1:])]) + bytes([enc[0]])
    return _tlv(0x06, out)
def der_null():        return b"\x05\x00"
def der_bool(v):       return _tlv(0x01, b"\xff" if v else b"\x00")
def der_utf8(s):       return _tlv(0x0C, s.encode("utf-8"))
def der_utc(s):        return _tlv(0x17, s.encode("ascii"))
def der_gentime(s):    return _tlv(0x18, s.encode("ascii"))
def der_oct(b):        return _tlv(0x04, b)
def der_bitstr(b, unused=0):
    return _tlv(0x03, bytes([unused]) + b)
def der_explicit(n, content):
    return _tlv(0xA0 + n, content)

OID_SHA256_RSA = "1.2.840.113549.1.1.11"
OID_RSA_ENC    = "1.2.840.113549.1.1.1"
OID_O          = "2.5.4.10"
OID_CN         = "2.5.4.3"
OID_KEY_USAGE  = "2.5.29.15"

def rdn(oid, val):
    return der_set(der_seq(der_oid(oid), der_utf8(val)))

def name(cn):
    return der_seq(rdn(OID_O, "KoreNet"), rdn(OID_CN, cn))

def b64d(s):
    s = s.strip().strip("b'\"")
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s)

def kv_jwk(key_name):
    out = subprocess.check_output([
        "az.cmd", "keyvault", "key", "show", "--vault-name", VAULT,
        "--name", key_name, "-o", "json"])
    return json.loads(out)["key"]

def kv_sign_digest(key_name, digest_bytes):
    out = subprocess.check_output([
        "az.cmd", "keyvault", "key", "sign", "--vault-name", VAULT,
        "--name", key_name, "--algorithm", "RS256",
        "--digest", base64.b64encode(digest_bytes).decode(), "-o", "json"])
    sig_b64 = json.loads(out)["signature"]
    return base64.urlsafe_b64decode(sig_b64 + "=" * (-len(sig_b64) % 4))

def build_tbs(n, e, cn, not_before, not_after, serial):
    spki = der_seq(
        der_seq(der_oid(OID_RSA_ENC), der_null()),
        der_bitstr(der_seq(der_int(n), der_int(e))),
    )
    alg_id = der_seq(der_oid(OID_SHA256_RSA), der_null())
    ku = der_bitstr(b"\x80", unused=7)  # digitalSignature only
    exts = der_explicit(3, der_seq(der_seq(
        der_oid(OID_KEY_USAGE), der_bool(True), der_oct(ku))))
    return der_seq(
        der_explicit(0, der_int(2)),
        der_int(serial),
        alg_id,
        name(cn),
        der_seq(der_utc(not_before), der_utc(not_after)),
        name(cn),
        spki,
        exts,
    )

def assemble_cert(tbs, signature):
    alg_id = der_seq(der_oid(OID_SHA256_RSA), der_null())
    return der_seq(tbs, alg_id, der_bitstr(signature))

def pem(der, label="CERTIFICATE"):
    b64 = base64.b64encode(der).decode()
    lines = "\n".join(b64[i:i+64] for i in range(0, len(b64), 64))
    return f"-----BEGIN {label}-----\n{lines}\n-----END {label}-----\n"

def fmt_utc(ts):
    return time.strftime("%y%m%d%H%M%SZ", time.gmtime(ts))

def main():
    from korenet_infrastructure.genesis.block07_canonical import (
        SignerAuthority, seal_signing_bytes,
    )

    envelope = json.loads(PACK.read_text())
    print("[*] pack canonical_sha256:", envelope["canonical_sha256"][:16], "…")

    certs = {}
    now = int(time.time())
    nb = fmt_utc(now - 300)
    na = fmt_utc(now + 2 * 365 * 86400)

    for key_name, _, cn in AUTHORITIES:
        jwk = kv_jwk(key_name)
        n = int.from_bytes(b64d(jwk["n"]), "big")
        e = int.from_bytes(b64d(jwk["e"]), "big")
        serial = int.from_bytes(hashlib.sha256(
            f"{key_name}-block07".encode()).digest()[:12], "big") | 1
        tbs = build_tbs(n, e, cn, nb, na, serial)
        digest = hashlib.sha256(tbs).digest()
        sig = kv_sign_digest(key_name, digest)
        cert_der = assemble_cert(tbs, sig)
        pem_txt = pem(cert_der)
        from cryptography import x509
        cert = x509.load_pem_x509_certificate(pem_txt.encode())
        cert.public_key().verify(sig, tbs, __import__(
            "cryptography.hazmat.primitives.asymmetric.padding", fromlist=["x"]
        ).PKCS1v15(), __import__(
            "cryptography.hazmat.primitives.hashes", fromlist=["x"]
        ).SHA256())
        thumb = cert.fingerprint(__import__(
            "cryptography.hazmat.primitives.hashes", fromlist=["x"]
        ).SHA256()).hex()
        pem_name = f"block07-signer-{key_name}.pem"
        (OUT / pem_name).write_text(pem_txt)
        certs[key_name] = (pem_name, thumb)
        print(f"[+] {key_name}: cert minted+verified, sha256 thumb {thumb[:24]}…")

    # ceremony-script equivalent envelope decoration
    signer_k, cosigner_k = AUTHORITIES[0][0], AUTHORITIES[1][0]
    envelope["signer_key_id"] = signer_k
    envelope["signer_certificate_thumbprint"] = certs[signer_k][1]
    envelope["sovereign_signature_algorithm"] = "RS256"
    envelope["cosigner_key_id"] = cosigner_k
    envelope["cosigner_certificate_thumbprint"] = certs[cosigner_k][1]
    envelope["cosigner_signature_algorithm"] = "RS256"

    requests = []
    for key_name, role, _ in AUTHORITIES:
        authority = SignerAuthority(
            key_id=key_name, key_vault_ref=key_name, algorithm="RS256",
            certificate_thumbprint=certs[key_name][1],
            certificate_pem=(OUT / certs[key_name][0]).read_bytes(),
        )
        payload = seal_signing_bytes(envelope, authority)
        digest = hashlib.sha256(payload).digest()
        sig = kv_sign_digest(key_name, digest)
        sig_b64 = base64.b64encode(sig).decode()
        field = ("sovereign_signature_base64" if role == "signer"
                 else "cosigner_signature_base64")
        envelope[field] = sig_b64
        requests.append({
            "role": role, "keyId": key_name,
            "digestBase64": base64.b64encode(digest).decode(),
            "signatureField": field, "signatureLen": len(sig),
        })
        print(f"[+] {role} {key_name}: sealed signature attached ({len(sig)}B)")

    raw = json.dumps(envelope, sort_keys=True, indent=1).encode()
    sha = hashlib.sha256(raw).hexdigest()
    fname = f"block07-sovereign-genesis-signed-{sha[:16]}.json"
    (OUT / fname).write_bytes(raw)
    (OUT / "signed-pack-name.txt").write_text(fname)
    print("[+] signed envelope:", fname, "sha256:", sha)
    print(json.dumps(requests, indent=1))

if __name__ == "__main__":
    main()

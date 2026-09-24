"""Mutual-TLS material handling for the FNB sovereign edge.

FNB issues its client certificate as a PKCS#12 bundle. OpenSSL (and therefore
httpx/ssl) can only load a certificate chain from files, so the bundle is
decrypted in memory and written to a private temp file with 0600 permissions
for the lifetime of the process. The material is never logged and never returned
over HTTP.
"""

from __future__ import annotations

import atexit
import base64
import os
import tempfile
from typing import Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12

from config import FnbEdgeConfig


class FnbTransportError(RuntimeError):
    """Raised when transport material is absent or unusable. Fail closed."""


_materialised: Optional[Tuple[str, str]] = None


def _write_private(data: bytes, suffix: str) -> str:
    handle, path = tempfile.mkstemp(suffix=suffix)
    try:
        os.write(handle, data)
    finally:
        os.close(handle)
    os.chmod(path, 0o600)
    atexit.register(_shred, path)
    return path


def _shred(path: str) -> None:
    """Best-effort removal of materialised key material at process exit."""
    try:
        if os.path.exists(path):
            with open(path, "r+b") as handle:
                length = os.path.getsize(path)
                handle.write(b"\x00" * length)
            os.remove(path)
    except OSError:
        pass


def materialise_client_certificate(config: FnbEdgeConfig) -> Optional[Tuple[str, str]]:
    """Decode the FNB PKCS#12 bundle into (cert_path, key_path).

    Returns None when no certificate is configured — valid only when the
    trusted-topology path is in use. Raises FnbTransportError when a bundle is
    present but cannot be loaded, so a corrupt bundle can never silently
    downgrade the connection to plain TLS.
    """
    global _materialised
    if _materialised is not None:
        return _materialised
    if not config.transport_certificate_configured:
        return None

    try:
        raw = base64.b64decode(config.transport_cert_pfx_base64, validate=True)
    except Exception as exc:
        raise FnbTransportError(
            "FNB transport certificate is not valid base64 PKCS#12 material"
        ) from exc

    password = config.transport_cert_password.encode() or None
    try:
        key, cert, chain = pkcs12.load_key_and_certificates(raw, password)
    except Exception as exc:
        raise FnbTransportError(
            "FNB transport certificate could not be loaded "
            "(bad password or corrupt PKCS#12)"
        ) from exc

    if key is None or cert is None:
        raise FnbTransportError(
            "FNB transport certificate bundle is missing a private key or leaf certificate"
        )

    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    for extra in chain or []:
        cert_pem += extra.public_bytes(serialization.Encoding.PEM)
    key_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    _materialised = (
        _write_private(cert_pem, "-fnb-edge-cert.pem"),
        _write_private(key_pem, "-fnb-edge-key.pem"),
    )
    return _materialised

"""Approval-envelope minting — the orchestrator signs its own RS256 envelopes
as the dedicated `finalisation-orchestrator` authority registered in the
executor's KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON. Signing happens in Azure
Key Vault; the private key never leaves the HSM boundary.

Envelope shape is byte-compatible with ApprovalEnvelope in the executor
(approvalEnvelope.ts). The executor still applies every gate: registry trust,
parameter-hash binding, nonce replay store, 5-minute lifetime, PNR preflight,
kill-switch, confirmation phrase."""
import base64
import secrets
from datetime import datetime, timedelta, timezone

from canonical import hash_parameters, canonicalize, sha256_hex

ENVELOPE_VERSION = 1
MAX_APPROVAL_LIFETIME_S = 5 * 60


def build_unsigned_envelope(
    *,
    authority_id: str,
    authority_role: str,
    source_channel: str,
    runbook_id: str,
    correlation_id: str,
    parameters: dict,
    lifetime_s: int = 240,
) -> dict:
    lifetime_s = min(lifetime_s, MAX_APPROVAL_LIFETIME_S)
    now = datetime.now(timezone.utc)
    return {
        "version": ENVELOPE_VERSION,
        "algorithm": "RS256",
        "authorityId": authority_id,
        "authorityRole": authority_role,
        "sourceChannel": source_channel,
        "runbookId": runbook_id,
        "correlationId": correlation_id,
        "parametersSha256": hash_parameters(parameters),
        "nonce": secrets.token_urlsafe(24),
        "issuedAt": now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z",
        "expiresAt": (now + timedelta(seconds=lifetime_s)).strftime("%Y-%m-%dT%H:%M:%S.")
        + f"{(now + timedelta(seconds=lifetime_s)).microsecond // 1000:03d}Z",
    }


def envelope_signing_digest(unsigned: dict) -> bytes:
    import hashlib

    return hashlib.sha256(canonicalize(unsigned).encode("utf-8")).digest()


def sign_envelope(crypto_client, unsigned: dict) -> dict:
    """Sign with the KV key. `crypto_client` is an azure.keyvault.keys.crypto
    CryptographyClient bound to rb-approval-finalisation-orchestrator."""
    from azure.keyvault.keys.crypto import SignatureAlgorithm

    digest = envelope_signing_digest(unsigned)
    result = crypto_client.sign(SignatureAlgorithm.rs256, digest)
    return {**unsigned, "signature": base64.b64encode(result.signature).decode("ascii")}


def nonce_sha256(envelope: dict) -> str:
    return sha256_hex(envelope["nonce"].encode("utf-8"))

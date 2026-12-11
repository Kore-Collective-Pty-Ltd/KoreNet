"""Real verification clients for the verification portal.

Two fail-closed adapters replace the previous canned-success stubs:

* ``verify_blockchain_transaction`` — EVM JSON-RPC lookup
  (``eth_getTransactionReceipt`` + ``eth_blockNumber``) against a
  config-driven endpoint. It reports ONLY what the chain returned:
  block number, status, and confirmations derived from the node's own
  latest block. It never invents confirmations, anchors or statuses.

* ``verify_korecert_certificate`` — KoreCert register lookup
  (``GET {KORECERT_URL}/api/v1/certificates/{id}``, falling back to the
  public ``/certificate/{id}`` verification view). ``valid`` is true only
  when KoreCert reports the record ``VERIFIED`` (issued here, signature
  still matches, not revoked).

Both raise ``VerificationSourceUnavailable`` when the required endpoint is
not configured and ``VerificationSourceError`` on transport/protocol
failure — the routes translate those into honest 503/502 responses.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

import requests

__all__ = [
    "VerificationSourceUnavailable",
    "VerificationSourceError",
    "resolve_rpc_url",
    "verify_blockchain_transaction",
    "verify_korecert_certificate",
]


class VerificationSourceUnavailable(RuntimeError):
    """No verifier endpoint is configured for the requested target."""


class VerificationSourceError(RuntimeError):
    """The configured verifier could not be reached or returned garbage."""


# Networks the portal UI offers. Only EVM JSON-RPC networks are verifiable
# here; bitcoin/korenet have no configured adapter and must fail honestly.
_EVM_NETWORKS = {"ethereum", "polygon", "bsc", "arbitrum", "optimism", "base"}

_RPC_ENV_BY_NETWORK = {
    "ethereum": ("BLOCKCHAIN_RPC_URL_ETHEREUM", "BLOCKCHAIN_RPC_URL_MAINNET"),
    "polygon": ("BLOCKCHAIN_RPC_URL_POLYGON", "BLOCKCHAIN_RPC_URL_MATIC"),
    "bsc": ("BLOCKCHAIN_RPC_URL_BSC", "BLOCKCHAIN_RPC_URL_BINANCE"),
    "arbitrum": ("BLOCKCHAIN_RPC_URL_ARBITRUM",),
    "optimism": ("BLOCKCHAIN_RPC_URL_OPTIMISM",),
    "base": ("BLOCKCHAIN_RPC_URL_BASE",),
}


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def resolve_rpc_url(network: str) -> str:
    """Resolve the JSON-RPC endpoint for ``network``.

    Order: ``BLOCKCHAIN_RPC_URL_<NETWORK>`` (uppercased network, plus known
    aliases), then the generic ``BLOCKCHAIN_RPC_URL``. Raises
    ``VerificationSourceUnavailable`` when nothing is configured.
    """
    network = (network or "").strip().lower()
    candidates = list(_RPC_ENV_BY_NETWORK.get(network, ()))
    candidates.append(f"BLOCKCHAIN_RPC_URL_{network.upper()}")
    candidates.append("BLOCKCHAIN_RPC_URL")
    for name in candidates:
        value = _env(name)
        if value:
            return value
    supported = ", ".join(sorted(_EVM_NETWORKS))
    raise VerificationSourceUnavailable(
        f"no JSON-RPC endpoint configured for network {network!r}; "
        f"set BLOCKCHAIN_RPC_URL_<NETWORK> or BLOCKCHAIN_RPC_URL "
        f"(EVM networks supported here: {supported}; bitcoin/korenet need a "
        f"dedicated verifier that is not wired)"
    )


def _rpc_call(rpc_url: str, method: str, params: list, *, timeout: float) -> Any:
    """One JSON-RPC round-trip; raises VerificationSourceError on failure."""
    payload = {
        "jsonrpc": "2.0",
        "id": int(time.time() * 1000),
        "method": method,
        "params": params,
    }
    try:
        resp = requests.post(
            rpc_url,
            json=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise VerificationSourceError(f"RPC endpoint unreachable: {exc}") from exc
    if resp.status_code != 200:
        raise VerificationSourceError(f"RPC endpoint HTTP {resp.status_code}")
    try:
        body = resp.json()
    except ValueError as exc:
        raise VerificationSourceError("RPC endpoint returned non-JSON") from exc
    if not isinstance(body, dict):
        raise VerificationSourceError("RPC endpoint returned a non-object")
    if body.get("error"):
        raise VerificationSourceError(f"RPC error: {body['error']}")
    if "result" not in body:
        raise VerificationSourceError("RPC response missing 'result'")
    return body["result"]


def _hex_to_int(value: Any) -> Optional[int]:
    if isinstance(value, str) and value.startswith("0x"):
        try:
            return int(value, 16)
        except ValueError:
            return None
    if isinstance(value, int):
        return value
    return None


def verify_blockchain_transaction(
    *,
    tx_hash: str,
    network: str,
    expected_anchor: Optional[str] = None,
    timeout: float = 15.0,
) -> Dict[str, Any]:
    """Verify an EVM transaction hash against the configured RPC endpoint.

    Returns a dict with ``valid`` plus only chain-derived fields:
    ``block_number``, ``status`` (``CONFIRMED``/``REVERTED``/``UNKNOWN``),
    ``confirmations`` (node latest block minus receipt block),
    ``from_address``, ``to_address``, ``gas_used`` and ``anchor_match``
    (``True``/``False`` when an expected anchor was supplied and could be
    compared to the tx hash or block hash, ``None`` when not supplied or not
    comparable).
    """
    network = (network or "").strip().lower()
    tx_hash = (tx_hash or "").strip()
    if not tx_hash:
        raise VerificationSourceError("transaction hash is required")
    if network not in _EVM_NETWORKS:
        raise VerificationSourceUnavailable(
            f"network {network!r} has no EVM JSON-RPC verifier wired "
            f"(supported: {', '.join(sorted(_EVM_NETWORKS))})"
        )
    rpc_url = resolve_rpc_url(network)

    receipt = _rpc_call(rpc_url, "eth_getTransactionReceipt", [tx_hash], timeout=timeout)
    if receipt is None:
        return {
            "valid": False,
            "network": network,
            "hash": tx_hash,
            "error": "transaction_not_found",
            "detail": "the configured RPC node has no receipt for this hash",
        }
    if not isinstance(receipt, dict):
        raise VerificationSourceError("malformed transaction receipt")

    block_number = _hex_to_int(receipt.get("blockNumber"))
    status_hex = receipt.get("status")
    status_code = _hex_to_int(status_hex)
    if status_code == 1:
        status = "CONFIRMED"
    elif status_code == 0:
        status = "REVERTED"
    else:
        status = "UNKNOWN"

    confirmations: Optional[int] = None
    latest = _rpc_call(rpc_url, "eth_blockNumber", [], timeout=timeout)
    latest_int = _hex_to_int(latest)
    if block_number is not None and latest_int is not None:
        confirmations = max(0, latest_int - block_number)

    anchor = (expected_anchor or "").strip() or None
    anchor_match: Optional[bool] = None
    if anchor:
        anchor_l = anchor.lower()
        candidates = {tx_hash.lower()}
        block_hash = receipt.get("blockHash")
        if isinstance(block_hash, str):
            candidates.add(block_hash.lower())
        anchor_match = anchor_l in candidates

    return {
        "valid": status == "CONFIRMED",
        "network": network,
        "hash": tx_hash,
        "block_number": block_number,
        "block_hash": receipt.get("blockHash"),
        "status": status,
        "confirmations": confirmations,
        "from_address": receipt.get("from"),
        "to_address": receipt.get("to"),
        "gas_used": _hex_to_int(receipt.get("gasUsed")),
        "anchor_match": anchor_match,
        "rpc_url_configured": True,
        "evidence": "evm-json-rpc-receipt",
    }


def korecert_base_url() -> str:
    base = _env("KORECERT_URL") or _env("KORECERT_BASE_URL")
    if not base:
        raise VerificationSourceUnavailable(
            "KORECERT_URL is not configured; certificate verification requires "
            "the KoreCert service endpoint"
        )
    return base.rstrip("/")


def verify_korecert_certificate(
    *,
    certificate_id: str,
    provided_signature: Optional[str] = None,
    timeout: float = 15.0,
) -> Dict[str, Any]:
    """Look up a certificate in KoreCert and report its real status.

    ``valid`` is true only when KoreCert reports ``VERIFIED``. When the
    caller supplies the signature printed on the certificate it is compared
    (constant-time) against the record signature and reported as
    ``signature_match``; a mismatch does not by itself invalidate the
    KoreCert record but is surfaced honestly.
    """
    certificate_id = (certificate_id or "").strip()
    if not certificate_id:
        raise VerificationSourceError("certificate id is required")
    base = korecert_base_url()

    # Preferred: the register record (includes signature + issuer detail).
    # Fallback: the public verification view (status only).
    record: Optional[Dict[str, Any]] = None
    status_only: Optional[Dict[str, Any]] = None
    last_exc: Optional[Exception] = None
    for path in (
        f"{base}/api/v1/certificates/{certificate_id}",
        f"{base}/certificate/{certificate_id}",
    ):
        try:
            resp = requests.get(
                path,
                headers={"Accept": "application/json"},
                timeout=timeout,
            )
        except requests.RequestException as exc:
            last_exc = exc
            continue
        if resp.status_code == 404:
            return {
                "valid": False,
                "cert_id": certificate_id,
                "error": "not_found",
                "detail": "KoreCert has no record for this certificate id",
            }
        if resp.status_code != 200:
            last_exc = VerificationSourceError(
                f"KoreCert HTTP {resp.status_code} for {path}"
            )
            continue
        try:
            body = resp.json()
        except ValueError:
            last_exc = VerificationSourceError("KoreCert returned non-JSON")
            continue
        if not isinstance(body, dict):
            last_exc = VerificationSourceError("KoreCert returned non-object")
            continue
        if "signature" in body or "certification" in body or "recipient" in body:
            record = body
        else:
            status_only = body
        break

    if record is None and status_only is None:
        raise VerificationSourceError(
            f"KoreCert unreachable or erroring: {last_exc}"
        )

    if status_only is not None and record is None:
        status = str(status_only.get("status", "")).upper()
        verification = status_only.get("verification") or {}
        cert = status_only.get("certification") or {}
        issuer = status_only.get("issuer") or {}
        return {
            "valid": status == "VERIFIED",
            "cert_id": certificate_id,
            "status": status or "UNKNOWN",
            "issued_date": status_only.get("issuedAtUtc")
            or cert.get("issuedDate"),
            "expiry_date": cert.get("expiryDate"),
            "issuer": issuer.get("company") or issuer.get("name"),
            "certification": cert.get("title"),
            "signature_match": None,
            "evidence": "korecert-verification-view",
        }

    assert record is not None
    certification = record.get("certification") or {}
    issuer = record.get("issuer") or {}
    recipient = record.get("recipient") or {}
    revoked = bool(record.get("revoked")) or bool(record.get("revocation"))
    record_status = str(record.get("status") or "").upper()
    # KoreCert derives VERIFIED itself in /certificate/{id}; the register
    # record carries raw fields, so derive honestly: revoked wins, then the
    # engine's own status field if present.
    if revoked:
        status = "REVOKED"
    elif record_status in {"VERIFIED", "REVOKED", "TAMPERED", "NOT_FOUND"}:
        status = record_status
    else:
        status = "UNVERIFIABLE"

    signature_match: Optional[bool] = None
    record_sig = record.get("signature")
    sig_in = (provided_signature or "").strip()
    if sig_in and isinstance(record_sig, str) and record_sig:
        import hmac as _hmac

        signature_match = _hmac.compare_digest(sig_in, record_sig)

    return {
        "valid": status == "VERIFIED",
        "cert_id": certificate_id,
        "status": status,
        "cert_type": certification.get("type") or certification.get("level"),
        "issued_date": record.get("issuedAtUtc")
        or certification.get("issuedDate"),
        "expiry_date": certification.get("expiryDate"),
        "issuer": issuer.get("company") or issuer.get("name"),
        "recipient": recipient.get("name") or recipient.get("koreId"),
        "certification": certification.get("title"),
        "signature_match": signature_match,
        "evidence": "korecert-register-record",
    }

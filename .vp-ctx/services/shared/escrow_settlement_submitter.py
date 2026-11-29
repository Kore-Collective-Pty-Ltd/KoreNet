"""Oracle submitter — carries a VERIFIED bank acknowledgement onto KoreEscrow.

This is the missing half of the escrow/RTGS bridge. ``KoreEscrow.sol`` exposes::

    function confirmSettlement(bytes32 koreId, string settlementRef, bytes32 offchainProofHash)
        external onlyOracle

``confirmSettlement`` RELEASES FUNDS to the beneficiary. It is therefore a
value-moving call, and the only thing standing between a bank message and an
irreversible on-chain release is the acknowledgement check in this module.

Two rules make that safe, and both are structural rather than advisory:

1. ``settlementRef`` is taken from the COUNTERPARTY's own acknowledgement
   (``reference``), obtained through ``require_verified_bank_acknowledgement``.
   It is never generated, defaulted, derived from internal state, or passed in
   by the caller. A caller cannot supply one; there is no parameter for it.
2. Every failure path raises. There is no bypass flag, no "force" mode and no
   fallback branch — the defect class this bridge exists to avoid is precisely
   a hardcoded positive that downstream cannot distinguish from a real bank
   response (see services/shared/bank_acknowledgement_guard.py).

Signing is delegated to Azure Key Vault (EC-HSM, secp256k1). The key never
leaves the HSM; this module only ever sends it a 32-byte keccak digest. The
Key Vault ES256K algorithm is used directly rather than through
``sovereign_crypto_core.hsm_backend``, because that backend applies its own
SHA-256 and Ethereum requires keccak-256 over the RLP-encoded transaction.

Configuration (all out-of-band, never inline):

    KORE_ESCROW_RPC_URL          KoreChain JSON-RPC endpoint
    KORE_ESCROW_CONTRACT         KoreEscrow contract address
    KORE_ORACLE_KEY_URL          Key Vault key URL for the oracle signer
    KORE_ESCROW_CHAIN_ID         expected chain id (asserted against the node)
    KORE_ESCROW_GENESIS_HASH     expected block-0 hash (asserted against the node)

The genesis check is not belt-and-braces. Two distinct KoreChain networks are
running that BOTH report chainId 7777 with different genesis blocks, and the
escrow contracts are deployed on only one of them. Chain id alone cannot tell
them apart, so it is not a sufficient guard for a value-moving call.

Nothing here deploys, arms, or schedules itself. It performs one submission
when called, and reports what the chain returned.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from typing import Any, Dict, Optional

import fencing
from bank_acknowledgement_guard import (
    BankAcknowledgementUnverifiedError,
    require_verified_bank_acknowledgement,
)

try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover - shared dir always ships together
    _pt = None

logger = logging.getLogger(__name__)

# secp256k1 group order; s values above the halfway point are non-canonical and
# are rejected by Ethereum clients (EIP-2).
_SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_SECP256K1_HALF_N = _SECP256K1_N // 2

_CONFIRM_SETTLEMENT_SIGNATURE = "confirmSettlement(bytes32,string,bytes32)"


class EscrowSubmissionRefused(RuntimeError):
    """Raised whenever a settlement confirmation must not be submitted."""


def _keccak(data: bytes) -> bytes:
    from eth_utils import keccak  # imported lazily so the module stays importable

    return keccak(data)


def _require_env(name: str) -> str:
    value = (os.environ.get(name) or "").strip()
    if not value:
        raise EscrowSubmissionRefused(
            f"{name} is not configured. Refusing to submit a settlement "
            "confirmation without an explicit, out-of-band configured target."
        )
    return value


def _to_bytes32(value: str, field: str) -> bytes:
    raw = value[2:] if value.startswith("0x") else value
    try:
        out = bytes.fromhex(raw)
    except ValueError as exc:
        raise EscrowSubmissionRefused(f"{field} is not valid hex: {value!r}") from exc
    if len(out) != 32:
        raise EscrowSubmissionRefused(
            f"{field} must be exactly 32 bytes, got {len(out)} from {value!r}"
        )
    return out


class KeyVaultOracleSigner:
    """secp256k1 signer whose private key never leaves Azure Key Vault."""

    def __init__(self, key_url: str, credential: object = None) -> None:
        self._key_url = key_url
        self._credential = credential
        self._crypto: object = None
        self._address: Optional[str] = None

    def _credentials(self) -> object:
        if self._credential is None:
            from azure.identity import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        return self._credential

    def _client(self) -> object:
        if self._crypto is None:
            from azure.keyvault.keys.crypto import CryptographyClient

            self._crypto = CryptographyClient(self._key_url, self._credentials())
        return self._crypto

    @property
    def address(self) -> str:
        """Ethereum address derived from the HSM key's public component."""
        if self._address is not None:
            return self._address

        from azure.keyvault.keys import KeyClient

        vault_url, _, tail = self._key_url.partition("/keys/")
        key_name = tail.split("/")[0]
        if not vault_url or not key_name:
            raise EscrowSubmissionRefused(
                f"KORE_ORACLE_KEY_URL is not a Key Vault key URL: {self._key_url!r}"
            )

        key = KeyClient(vault_url, self._credentials()).get_key(key_name)
        x = int.from_bytes(key.key.x, "big")
        y = int.from_bytes(key.key.y, "big")
        uncompressed = x.to_bytes(32, "big") + y.to_bytes(32, "big")
        self._address = "0x" + _keccak(uncompressed)[-20:].hex()
        return self._address

    def sign_digest(self, digest: bytes) -> tuple:
        """Return ``(r, s, recovery_id)`` for a 32-byte keccak digest."""
        if len(digest) != 32:
            raise EscrowSubmissionRefused(
                f"refusing to sign a {len(digest)}-byte value; expected a 32-byte digest"
            )

        from azure.keyvault.keys.crypto import SignatureAlgorithm

        result = self._client().sign(SignatureAlgorithm.es256_k, digest)
        signature = result.signature
        if not signature or len(signature) != 64:
            raise EscrowSubmissionRefused(
                "Key Vault returned no usable ES256K signature "
                f"(got {len(signature or b'')} bytes)"
            )

        r = int.from_bytes(signature[:32], "big")
        s = int.from_bytes(signature[32:], "big")
        if s > _SECP256K1_HALF_N:  # canonicalise to low-s or the node rejects it
            s = _SECP256K1_N - s

        recovery_id = self._recover_id(digest, r, s)
        return r, s, recovery_id

    def _recover_id(self, digest: bytes, r: int, s: int) -> int:
        """Pick the recovery id that reproduces this HSM key's own address."""
        from eth_keys.datatypes import Signature

        expected = self.address.lower()
        for candidate in (0, 1):
            try:
                public_key = Signature(
                    vrs=(candidate, r, s)
                ).recover_public_key_from_msg_hash(digest)
            except Exception:  # noqa: BLE001 - a failed candidate is not an error
                continue
            if public_key.to_checksum_address().lower() == expected:
                return candidate
        raise EscrowSubmissionRefused(
            "no recovery id reproduces the oracle address; the signature does "
            "not correspond to the configured Key Vault key"
        )


def _encode_confirm_settlement(
    kore_id: bytes, settlement_ref: str, proof_hash: bytes
) -> bytes:
    try:
        from eth_abi import encode as abi_encode
    except Exception as exc:  # noqa: BLE001
        raise EscrowSubmissionRefused(f"eth_abi is not importable: {exc}") from exc

    selector = _keccak(_CONFIRM_SETTLEMENT_SIGNATURE.encode())[:4]
    return selector + abi_encode(
        ["bytes32", "string", "bytes32"], [kore_id, settlement_ref, proof_hash]
    )


# ---- canonical payment-truth controls (AtomicLegLedger + PaymentDedupe) ----
#
# The SubmissionJournal remains the AUTHORITATIVE idempotency boundary
# (INTENT -> SUBMITTED -> CONFIRMED with crash recovery). The controls below
# add the canonical truth surface on top: a durable dedupe record on the
# payment identity and an atomic leg that can only reach SETTLED with the
# on-chain transaction hash as evidence_ref — no finality claim without
# evidence. Both degrade to a loud warning when payment_truth is absent;
# they never replace the journal.

_LEG_LEG_NAME = "confirmSettlement"
_leg_lock = threading.Lock()
_leg_ledger: "Optional[Any]" = None
_dedupe: "Optional[Any]" = None
_dedupe_init = False


def _store_dir() -> str:
    return os.path.dirname(os.path.abspath(__file__))


class _JsonLegStore(dict):
    """Minimal MutableMapping backing for AtomicLegLedger: a JSON object
    mapping leg_id -> serialised LegRecord, rewritten on every mutation so
    leg state survives process restart."""

    def __init__(self, path: str) -> None:
        super().__init__()
        self._path = path
        try:
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    self.update(data)
        except (OSError, json.JSONDecodeError):
            pass

    def __setitem__(self, key: str, value: Any) -> None:
        super().__setitem__(key, value)
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self._path)), exist_ok=True)
            tmp = self._path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self, fh, sort_keys=True)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self._path)
        except OSError as exc:  # pragma: no cover - disk failure surfaces at read
            logger.error("escrow leg store write failed: %s", exc)


def _leg_ledger_instance() -> "Optional[Any]":
    global _leg_ledger
    if _leg_ledger is not None or _pt is None:
        return _leg_ledger
    path = os.environ.get("ESCROW_LEG_STORE_PATH", "").strip() or os.path.join(
        _store_dir(), ".escrow-legs.json"
    )
    _leg_ledger = _pt.AtomicLegLedger(store=_JsonLegStore(path))
    return _leg_ledger


def _dedupe_instance() -> "Optional[Any]":
    global _dedupe, _dedupe_init
    if _dedupe_init:
        return _dedupe
    _dedupe_init = True
    if _pt is None:
        logger.warning(
            "payment_truth unavailable — escrow submitter dedupe/leg controls "
            "disabled (SubmissionJournal idempotency unaffected)"
        )
        return None
    path = os.environ.get("ESCROW_SUBMITTER_DEDUPE_PATH", "").strip() or os.path.join(
        _store_dir(), ".escrow-dedupe.jsonl"
    )
    try:
        _dedupe = _pt.PaymentDedupe(_pt.JsonlDedupeStore(path))
    except Exception as exc:  # noqa: BLE001
        logger.error("escrow submitter dedupe store unavailable: %s", exc)
        _dedupe = None
    return _dedupe


def _truth_dedupe_check(
    kore_id: str,
    settlement_ref: str,
    counterparty: str,
    payment_reference: str,
) -> None:
    """Record the submission attempt on (kore_id, instruction hash).

    Same-id/different-instruction raises ``DedupeConflict`` — a mutated
    release instruction fails closed before any signing. Replays of the
    identical instruction return ``duplicate=True``; the SubmissionJournal
    remains the authority on replay semantics, so the flag is audit-only.
    """
    dedupe = _dedupe_instance()
    if dedupe is None:
        return
    ihash = _pt.instruction_digest(
        {
            "koreId": kore_id,
            "settlementRef": settlement_ref,
            "counterparty": counterparty,
            "paymentReference": payment_reference,
        }
    )
    try:
        dedupe.check(kore_id, ihash, channel="escrow-confirmSettlement")
    except _pt.PaymentTruthError:
        raise
    except Exception as exc:  # noqa: BLE001 - audit control must not block
        logger.error("escrow submitter dedupe check failed: %s", exc)


def _open_or_get_leg(kore_id: str, correlation_id: str) -> "Optional[Any]":
    """Return the live atomic leg for this escrow release, opening one if none.

    A leg already SETTLED for this kore_id means the release was already
    evidenced — refuse (the journal replay path normally catches this first;
    reaching here with a settled leg is an inconsistency, fail closed).
    """
    ledger = _leg_ledger_instance()
    if ledger is None:
        return None
    with _leg_lock:
        try:
            legs = ledger.legs(kore_id)
        except Exception as exc:  # noqa: BLE001
            logger.error("escrow leg lookup failed: %s", exc)
            return None
        live = [
            l
            for l in legs
            if l.leg_name == _LEG_LEG_NAME
            and l.state
            in (
                _pt.LegState.SUBMITTED,
                _pt.LegState.ACKNOWLEDGED,
                _pt.LegState.INDETERMINATE,
            )
        ]
        if any(l.state == _pt.LegState.SETTLED for l in legs):
            raise EscrowSubmissionRefused(
                f"escrow leg for koreId {kore_id!r} is already SETTLED with "
                "on-chain evidence — refusing a duplicate release claim"
            )
        if live:
            return live[-1]
        try:
            return ledger.open_leg(
                kore_id,
                _LEG_LEG_NAME,
                details={"correlationId": correlation_id},
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("escrow leg open failed: %s", exc)
            return None


def _leg_transition(leg: "Optional[Any]", state: Any, evidence_ref: str = "") -> None:
    """Best-effort leg transition; leg bookkeeping never masks the real
    submission outcome (the journal + receipt remain authoritative)."""
    if leg is None or _pt is None:
        return
    try:
        with _leg_lock:
            _leg_ledger_instance().transition(
                leg.leg_id, state, evidence_ref=evidence_ref
            )
    except Exception as exc:  # noqa: BLE001
        logger.error("escrow leg transition %s failed: %s", state, exc)


def _journal_and_key(
    kore_id: str, settlement_ref: str, journal: Optional[fencing.SubmissionJournal]
) -> "tuple[fencing.SubmissionJournal, str]":
    """Dedupe identity: one journal record per (koreId, settlementRef) release."""
    resolved = journal if journal is not None else fencing.journal_from_env(
        fallback_dir=os.path.join(
            os.path.dirname(os.path.abspath(__file__)), ".escrow-journal"
        )
    )
    key = fencing.submission_key(
        "escrow-confirmSettlement", kore_id.lower(), settlement_ref
    )
    return resolved, key


def _recover_in_flight(
    web3: Any,
    record: "fencing.JournalRecord",
    journal: fencing.SubmissionJournal,
    correlation_id: str,
) -> Dict[str, Any]:
    """Ambiguous-submission recovery: a prior attempt reached SUBMITTED, so a
    transaction hash exists. Check the ORIGINAL execution before any resubmit
    — blindly re-signing is how releases get duplicated."""
    tx_ref = record.submission_ref
    if not tx_ref:
        raise EscrowSubmissionRefused(
            f"escrow submission {record.key} is marked SUBMITTED but carries no "
            "transaction reference; cannot determine the original execution — "
            "manual reconciliation required"
        )
    try:
        receipt = web3.eth.get_transaction_receipt(tx_ref)
    except Exception as exc:
        raise EscrowSubmissionRefused(
            f"cannot fetch receipt for the original escrow transaction "
            f"{tx_ref}: {exc}. Refusing to resubmit while the original "
            "execution is undetermined."
        ) from exc
    if receipt is None:
        raise EscrowSubmissionRefused(
            f"original escrow transaction {tx_ref} is not yet mined (or was "
            "dropped). Refusing to resubmit — wait for the original execution "
            "to resolve, then retry."
        )
    if receipt.status == 1:
        result = dict(record.result or {})
        result.setdefault("transactionHash", tx_ref)
        result.setdefault("blockNumber", receipt.blockNumber)
        result.setdefault("status", "CONFIRMED_ON_CHAIN")
        result["correlationId"] = correlation_id
        result["idempotentReplay"] = True
        journal.mark_confirmed(record.key, result)
        return result
    journal.mark_failed(
        record.key, f"original transaction {tx_ref} reverted on-chain"
    )
    raise EscrowSubmissionRefused(
        f"original escrow transaction {tx_ref} reverted on-chain. The escrow "
        "was NOT released; investigate before any resubmission."
    )


def submit_settlement_confirmation(
    *,
    kore_id: str,
    counterparty: str,
    payment_reference: str,
    correlation_id: Optional[str] = None,
    gas_limit: int = 250_000,
    credential: object = None,
    journal: Optional[fencing.SubmissionJournal] = None,
) -> Dict[str, Any]:
    """Release a KoreEscrow entry against a verified counterparty acknowledgement.

    ``settlementRef`` is taken from the acknowledgement and cannot be supplied by
    the caller. Raises ``BankAcknowledgementUnverifiedError`` if no genuine
    acknowledgement exists, and ``EscrowSubmissionRefused`` for every other
    failure. Never returns a partial or assumed success.

    Idempotency: the (koreId, settlementRef) pair is journaled through
    ``fencing.SubmissionJournal`` — INTENT is persisted before signing, the
    transaction hash is persisted the instant the leg is dispatched, and a
    retry (same or different replica, post-restart) replays the recorded
    outcome or checks the ORIGINAL transaction instead of resubmitting.
    """
    correlation_id = correlation_id or str(uuid.uuid4())

    # 1. The gate. No acknowledgement, no submission — this raises, by design.
    acknowledgement = require_verified_bank_acknowledgement(
        counterparty, payment_reference
    )
    settlement_ref = str(acknowledgement.get("reference", "")).strip()
    if not settlement_ref:
        raise EscrowSubmissionRefused(
            "verified acknowledgement carries no counterparty reference; "
            "refusing to write an empty settlementRef on-chain"
        )

    rpc_url = _require_env("KORE_ESCROW_RPC_URL")
    contract_address = _require_env("KORE_ESCROW_CONTRACT")
    key_url = _require_env("KORE_ORACLE_KEY_URL")
    expected_chain_id = int(_require_env("KORE_ESCROW_CHAIN_ID"))
    _require_env("KORE_ESCROW_GENESIS_HASH")

    kore_id_bytes = _to_bytes32(kore_id, "kore_id")

    # The proof hash commits to the acknowledgement we acted on, so the on-chain
    # record can later be tied back to the exact bank message.
    proof_payload = json.dumps(
        {
            "koreId": kore_id,
            "counterparty": counterparty,
            "paymentReference": payment_reference,
            "acknowledgement": acknowledgement,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    proof_hash = _keccak(proof_payload)

    from web3 import Web3

    web3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 30}))

    # 2. Idempotency boundary — BEFORE signing. A CONFIRMED record replays its
    # result; a SUBMITTED record means the original execution must be checked,
    # never blindly re-signed.
    journal, j_key = _journal_and_key(kore_id, settlement_ref, journal)
    begun = journal.begin(
        j_key,
        fencing.payload_hash(
            {
                "koreId": kore_id,
                "settlementRef": settlement_ref,
                "counterparty": counterparty,
                "paymentReference": payment_reference,
            }
        ),
    )
    if not begun.fresh:
        prior = begun.record
        if prior.status == fencing.JOURNAL_CONFIRMED:
            result = dict(prior.result or {})
            result["correlationId"] = correlation_id
            result["idempotentReplay"] = True
            return result
        if prior.status == fencing.JOURNAL_SUBMITTED:
            return _recover_in_flight(web3, prior, journal, correlation_id)
        # INTENT (crashed before dispatch) or FAILED — safe to proceed.

    # Canonical truth layer (advisory over the journal): durable dedupe on the
    # payment identity — a mutated release instruction fails closed here —
    # and an atomic leg that tracks this release's on-chain evidence.
    _truth_dedupe_check(kore_id, settlement_ref, counterparty, payment_reference)
    leg = _open_or_get_leg(kore_id, correlation_id)

    if not web3.is_connected():
        raise EscrowSubmissionRefused(f"KoreChain RPC at {rpc_url} is unreachable")

    chain_id = web3.eth.chain_id
    if chain_id != expected_chain_id:
        raise EscrowSubmissionRefused(
            f"chain id mismatch: node reports {chain_id}, expected "
            f"{expected_chain_id}. Refusing to submit to an unintended chain."
        )

    expected_genesis = _require_env("KORE_ESCROW_GENESIS_HASH").lower()
    genesis = web3.eth.get_block(0)["hash"].hex()
    if not genesis.startswith("0x"):
        genesis = "0x" + genesis
    if genesis.lower() != expected_genesis:
        raise EscrowSubmissionRefused(
            f"genesis mismatch: node block 0 is {genesis}, expected "
            f"{expected_genesis}. Chain id {chain_id} is shared by more than one "
            "KoreChain network; refusing to submit to the wrong one."
        )

    signer = KeyVaultOracleSigner(key_url, credential=credential)
    oracle_address = Web3.to_checksum_address(signer.address)

    # The contract will revert a non-oracle caller; check first so we fail with a
    # diagnosable message instead of burning gas on a guaranteed revert.
    on_chain_oracle = web3.eth.call(
        {
            "to": Web3.to_checksum_address(contract_address),
            "data": _keccak(b"oracle()")[:4],
        }
    )
    if on_chain_oracle and len(on_chain_oracle) >= 32:
        declared = Web3.to_checksum_address("0x" + on_chain_oracle[-20:].hex())
        if declared != oracle_address:
            raise EscrowSubmissionRefused(
                f"contract oracle is {declared} but the configured Key Vault key "
                f"is {oracle_address}; this signer is not the escrow oracle"
            )

    data = _encode_confirm_settlement(kore_id_bytes, settlement_ref, proof_hash)
    transaction = {
        "nonce": web3.eth.get_transaction_count(oracle_address),
        "gasPrice": web3.eth.gas_price,
        "gas": gas_limit,
        "to": Web3.to_checksum_address(contract_address),
        "value": 0,
        "data": data,
        "chainId": chain_id,
    }

    import rlp

    unsigned = [
        transaction["nonce"],
        transaction["gasPrice"],
        transaction["gas"],
        bytes.fromhex(transaction["to"][2:]),
        transaction["value"],
        data,
        chain_id,
        0,
        0,
    ]
    digest = _keccak(rlp.encode(unsigned))
    r, s, recovery_id = signer.sign_digest(digest)

    signed = rlp.encode(
        [
            transaction["nonce"],
            transaction["gasPrice"],
            transaction["gas"],
            bytes.fromhex(transaction["to"][2:]),
            transaction["value"],
            data,
            recovery_id + 35 + (chain_id * 2),  # EIP-155
            r,
            s,
        ]
    )

    logger.info(
        json.dumps(
            {
                "event": "ESCROW_SETTLEMENT_SUBMITTING",
                "correlationId": correlation_id,
                "koreId": kore_id,
                "counterparty": counterparty,
                "paymentReference": payment_reference,
                "settlementRefSource": acknowledgement.get("source"),
                "settlementRefChannel": acknowledgement.get("channel"),
                "oracle": oracle_address,
                "chainId": chain_id,
                "timestampUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
    )

    tx_hash = web3.eth.send_raw_transaction(signed)

    # In-flight state is persisted BEFORE waiting on the leg: a crash between
    # dispatch and receipt leaves a SUBMITTED record carrying this tx hash, so
    # the next attempt checks the original execution instead of resubmitting.
    tx_hash_hex = tx_hash.hex()
    journal.mark_submitted(j_key, tx_hash_hex)
    _leg_transition(leg, _pt.LegState.ACKNOWLEDGED if _pt else None, evidence_ref=tx_hash_hex)

    try:
        receipt = web3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
    except Exception as exc:
        # Outcome undetermined — the leg is INDETERMINATE (first-class, never
        # upgraded); the journal holds the tx hash for the retry path.
        _leg_transition(leg, _pt.LegState.INDETERMINATE if _pt else None)
        raise EscrowSubmissionRefused(
            f"escrow transaction {tx_hash_hex} was submitted but its outcome is "
            f"undetermined ({exc}). The journal holds the transaction hash — "
            "retry to check the original execution; do NOT resubmit blindly."
        ) from exc

    if receipt.status != 1:
        journal.mark_failed(
            j_key, f"confirmSettlement reverted on-chain (tx {tx_hash_hex})"
        )
        _leg_transition(leg, _pt.LegState.FAILED if _pt else None)
        raise EscrowSubmissionRefused(
            f"confirmSettlement reverted on-chain (tx {tx_hash_hex}). "
            "The escrow has NOT been released."
        )

    result = {
        "status": "CONFIRMED_ON_CHAIN",
        "correlationId": correlation_id,
        "koreId": kore_id,
        "settlementRef": settlement_ref,
        "acknowledgementSource": acknowledgement.get("source"),
        "acknowledgementChannel": acknowledgement.get("channel"),
        "offchainProofHash": "0x" + proof_hash.hex(),
        "transactionHash": tx_hash_hex,
        "blockNumber": receipt.blockNumber,
        "oracle": oracle_address,
        "chainId": chain_id,
        "genesisHash": genesis,
    }
    journal.mark_confirmed(j_key, result)
    # SETTLED requires evidence_ref — the mined transaction hash IS the
    # on-chain evidence. No evidence, no settled claim (enforced by
    # AtomicLegLedger itself).
    _leg_transition(leg, _pt.LegState.SETTLED if _pt else None, evidence_ref=tx_hash_hex)
    if leg is not None:
        result["legId"] = leg.leg_id
        result["legState"] = _pt.LegState.SETTLED.value if _pt else "settled"
    logger.info(json.dumps({"event": "ESCROW_SETTLEMENT_CONFIRMED", **result}))
    return result


__all__ = [
    "BankAcknowledgementUnverifiedError",
    "EscrowSubmissionRefused",
    "KeyVaultOracleSigner",
    "submit_settlement_confirmation",
]

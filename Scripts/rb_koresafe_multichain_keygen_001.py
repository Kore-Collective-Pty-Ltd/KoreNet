#!/usr/bin/env python3
"""
RB-KORESAFE-MULTICHAIN-KEYGEN-001 — keygen for KORESAFE-BWMAIDEN-INF-20261219.

Creates the three receiving legs of a new KoreSafe wallet:
  ethereum  USDT/ERC20  (evm key)
  tron      USDT/TRC20  (tron key)
  bitcoin   BTC         (btc key — P2WPKH bech32 + P2PKH legacy)

One secp256k1 key per domain. Private material is pushed to koreconfigsa Key
Vault as secrets (genesis-signer custody policy); it is never printed, never
written to evidence, never on disk. Output is an address BINDING PROPOSAL plus a
PAIRING PROPOSAL to the owner's Infinity vault — both require owner seal.

Modes (executor contract — KORENET_RUNBOOK_PARAMETERS / KORENET_CONFIRMATION_PHRASE):
  default            DRY_RUN — ephemeral keys, proposal only, keys discarded.
  execute=true       requires the exact confirmation phrase; refuses if any
                     target secret already exists (no overwrite) and fails
                     closed if any push fails.

Moves no money. Funding the addresses is a separate gated runbook.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-KORESAFE-MULTICHAIN-KEYGEN-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
WALLET_ID = "KORESAFE-BWMAIDEN-INF-20261219"
PAIRED_VAULT_ID = "KORE-VLT-INFINITY-F41C8DB1"
VAULT_NAME = "koreconfigsa"
DOMAINS = ("evm", "tron", "btc")

REPO = Path(__file__).resolve().parent.parent
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BECH32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


class GateRefused(RuntimeError):
    pass


def b58check(prefix: bytes, payload: bytes) -> str:
    body = prefix + payload
    raw = body + hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4]
    n = int.from_bytes(raw, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    pad = len(raw) - len(raw.lstrip(b"\x00"))
    return "1" * pad + out


def ripemd160(data: bytes) -> bytes:
    try:
        return hashlib.new("ripemd160", data).digest()
    except ValueError:
        from Crypto.Hash import RIPEMD160  # pycryptodome fallback (OpenSSL 3 builds)

        return RIPEMD160.new(data).digest()


def _bech32_polymod(values: list[int]) -> int:
    gen = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    chk = 1
    for v in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def _convertbits(data: bytes, frombits: int, tobits: int) -> list[int]:
    acc, bits, ret, maxv = 0, 0, [], (1 << tobits) - 1
    for b in data:
        acc = (acc << frombits) | b
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if bits:
        ret.append((acc << (tobits - bits)) & maxv)
    return ret


def p2wpkh(h160: bytes, hrp: str = "bc") -> str:
    data = [0] + _convertbits(h160, 8, 5)
    hrp_exp = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    pm = _bech32_polymod(hrp_exp + data + [0] * 6) ^ 1
    checksum = [(pm >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(BECH32[d] for d in data + checksum)


def evm_address(privkey: bytes) -> str:
    from eth_account import Account

    return Account.from_key(privkey).address


def tron_address(privkey: bytes) -> str:
    return b58check(b"\x41", bytes.fromhex(evm_address(privkey)[2:]))


def btc_addresses(privkey: bytes) -> dict[str, str]:
    try:
        from coincurve import PrivateKey

        pub = PrivateKey(privkey).public_key.format(compressed=True)
    except ImportError:
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.serialization import (
            Encoding,
            PublicFormat,
        )

        priv = ec.derive_private_key(int.from_bytes(privkey, "big"), ec.SECP256K1())
        pub = priv.public_key().public_bytes(Encoding.X962, PublicFormat.CompressedPoint)
    h160 = ripemd160(hashlib.sha256(pub).digest())
    return {"p2wpkh": p2wpkh(h160), "p2pkh": b58check(b"\x00", h160)}


def derive(keys: dict[str, bytes]) -> dict[str, dict]:
    btc = btc_addresses(keys["btc"])
    return {
        "ethereum": {
            "chain": "ethereum-mainnet",
            "standard": "ERC20",
            "asset": "USDT",
            "deposit": evm_address(keys["evm"]),
            "kvSecret": f"{WALLET_ID}-evm",
        },
        "tron": {
            "chain": "tron-mainnet",
            "standard": "TRC20",
            "asset": "USDT",
            "deposit": tron_address(keys["tron"]),
            "kvSecret": f"{WALLET_ID}-tron",
        },
        "bitcoin": {
            "chain": "bitcoin-mainnet",
            "asset": "BTC",
            "deposit": btc["p2wpkh"],
            "depositLegacy": btc["p2pkh"],
            "kvSecret": f"{WALLET_ID}-btc",
        },
    }


def resolve_mode(env: dict[str, str]) -> bool:
    """True = execute. Fails closed on any malformed or unconfirmed execute request."""
    raw = env.get("KORENET_RUNBOOK_PARAMETERS") or "{}"
    try:
        params = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GateRefused(f"malformed KORENET_RUNBOOK_PARAMETERS: {exc}") from exc
    if (
        not isinstance(params, dict)
        or params.get("execute") is not True
        or params.get("dryRun") is True
    ):
        return False
    if env.get("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION_PHRASE:
        raise GateRefused("execute requires the exact confirmation phrase")
    return True


def _secret_client():
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    url = (
        os.environ.get("KORESAFE_VAULT_URL")
        or os.environ.get("KORECHAIN_SIGNER_VAULT_URL")
        or f"https://{VAULT_NAME}.vault.azure.net"
    )
    return SecretClient(vault_url=url, credential=DefaultAzureCredential())


def assert_secrets_absent(client) -> None:
    from azure.core.exceptions import ResourceNotFoundError

    for d in DOMAINS:
        name = f"{WALLET_ID}-{d}"
        try:
            client.get_secret(name)
        except ResourceNotFoundError:
            continue
        raise GateRefused(
            f"secret {name} already exists — refusing to overwrite wallet keys"
        )


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    try:
        execute = resolve_mode(dict(os.environ))
    except GateRefused as exc:
        print(
            json.dumps(
                {
                    "runbook": RUNBOOK_ID,
                    "status": "REFUSED",
                    "reason": str(exc),
                    "correlationId": correlation_id,
                    "severity": "HIGH",
                    "topic": "korenet-vault-errors",
                }
            )
        )
        return 2

    keys = {d: os.urandom(32) for d in DOMAINS}
    for d, k in keys.items():
        # secp256k1 order bound — regenerate the (astronomically rare) out-of-range key
        while (
            not 0
            < int.from_bytes(k, "big")
            < 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
        ):
            k = os.urandom(32)
        keys[d] = k
    addresses = derive(keys)

    status = "BINDING-PROPOSAL — requires owner seal to activate"
    if execute:
        try:
            client = _secret_client()
            assert_secrets_absent(client)
            pushed = {}
            for d in DOMAINS:
                try:
                    client.set_secret(f"{WALLET_ID}-{d}", keys[d].hex())
                    pushed[d] = "PUSHED"
                except Exception as exc:  # noqa: BLE001
                    pushed[d] = "FAILED"
                    print(
                        json.dumps(
                            {
                                "event": "KEYVAULT_PUSH_FAILED",
                                "secret": f"{WALLET_ID}-{d}",
                                "error": type(exc).__name__,
                                "correlationId": correlation_id,
                                "severity": "CRITICAL",
                                "topic": "korenet-vault-errors",
                            }
                        ),
                        file=sys.stderr,
                    )
                    break
        except GateRefused as exc:
            print(
                json.dumps(
                    {
                        "runbook": RUNBOOK_ID,
                        "status": "REFUSED",
                        "reason": str(exc),
                        "correlationId": correlation_id,
                        "severity": "HIGH",
                        "topic": "korenet-vault-errors",
                    }
                )
            )
            return 2
        if not all(pushed.get(d) == "PUSHED" for d in DOMAINS):
            status = "REFUSED — key push incomplete; proposal not sealed"
    else:
        pushed = {d: "DRY-RUN ephemeral — discarded" for d in DOMAINS}
    keys.clear()

    receipt = {
        "runbook": RUNBOOK_ID,
        "correlationId": correlation_id,
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "keyPush": pushed,
        "bindings": {
            "walletId": WALLET_ID,
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "keyCustody": f"{VAULT_NAME} Key Vault secrets (genesis-signer policy)",
            "addresses": addresses,
            "status": status,
        },
        "pairingProposal": {
            "walletId": WALLET_ID,
            "vaultId": PAIRED_VAULT_ID,
            "state": "PAIRING-PROPOSED",
            "note": "owner seal required; pairing grants no balance and moves no funds",
        },
        "movesMoney": False,
    }
    evidence = Path(
        os.environ.get(
            "KORENET_SOVEREIGN_EVIDENCE_DIR",
            REPO / "deployments" / "sovereign_evidence",
        )
    )
    evidence.mkdir(parents=True, exist_ok=True)
    out = evidence / (
        f"koresafe-multichain-keygen-{'exec' if execute else 'dryrun'}-"
        f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    )
    out.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    print(json.dumps(receipt, indent=1))
    return 0 if status.startswith("BINDING-PROPOSAL") else 1


if __name__ == "__main__":
    raise SystemExit(main())

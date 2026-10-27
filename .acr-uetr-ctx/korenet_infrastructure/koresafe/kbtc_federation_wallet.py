"""KoreSafe wallet for KoreBTC signet federation (second federation pubkey).

Provisions a real secp256k1 keypair, stores it in the LICK-encrypted KoreSafe
keystore, merges the compressed pubkey into the federation quorum (2-of-3),
and emits vault-pairing evidence bound to ``VAULT_KOREBTC``.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from korenet_infrastructure.korebtc.korebtc_genesis_orchestrator import (
    FederationQuorum,
    _parse_pubkeys,
)
from korenet_infrastructure.koresafe.wallet_provisioner import (
    KoreSafeProvisioningError,
    KoreSafeWalletProvisioner,
    _encrypt_private_key,
    load_hmac_key_from_env,
)
from korenet_infrastructure.sovereign._evidence import (
    canonical_sha256,
    evidence_dir,
    lick_sign,
    utcnow,
)

try:
    from eth_account import Account as _EthAccount
    from eth_keys import keys as _EthKeys
except Exception as exc:  # pragma: no cover
    _EthAccount = None
    _EthKeys = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None

logger = logging.getLogger(__name__)

DEFAULT_VAULT_ID = "VAULT_KOREBTC"
DEFAULT_THRESHOLD = 2
DEFAULT_TOTAL_KEYS = 3
CHAIN_SLUG = "KBTC"


def derive_compressed_secp256k1_pubkey_hex(private_bytes: bytes) -> str:
    """Return 66-char hex compressed secp256k1 pubkey (02/03 prefix)."""
    if _EthKeys is None:
        raise KoreSafeProvisioningError(f"eth_keys required: {_IMPORT_ERROR!r}")
    if len(private_bytes) != 32:
        raise KoreSafeProvisioningError("expected 32-byte secp256k1 private key")
    return _EthKeys.PrivateKey(private_bytes).public_key.to_compressed_bytes().hex()


def parse_pubkey_csv(raw: str) -> List[str]:
    """Parse comma-separated federation pubkeys; return normalized lowercase hex list."""
    if not raw or not raw.strip():
        return []
    keys = [pk.hex() for pk in _parse_pubkeys(raw)]
    return keys


def merge_federation_pubkeys(
    existing: Sequence[str],
    new_key: str,
    *,
    total_keys: int = DEFAULT_TOTAL_KEYS,
) -> Tuple[str, List[str]]:
    """Merge ``new_key`` into ``existing``; return CSV and ordered list (max ``total_keys``)."""
    ordered: List[str] = []
    seen: set[str] = set()
    for token in list(existing) + [new_key.strip().lower()]:
        t = token.strip().lower()
        if not t or t in seen:
            continue
        if len(t) != 66 or t[:2] not in ("02", "03"):
            raise KoreSafeProvisioningError(
                f"invalid federation pubkey (expected 66 hex chars): {t[:16]}..."
            )
        seen.add(t)
        ordered.append(t)
        if len(ordered) >= total_keys:
            break
    if len(ordered) < 2:
        raise KoreSafeProvisioningError(
            f"federation requires at least 2 pubkeys after merge; have {len(ordered)}"
        )
    return ",".join(ordered), ordered


@dataclass(frozen=True)
class KbtcKoresafeProvisionResult:
    wallet_kore_id: str
    compressed_pubkey_hex: str
    federation_pubkeys_csv: str
    federation_pubkeys: List[str]
    threshold: int
    quorum: FederationQuorum
    vault_id: str
    paired_vault_id: str
    evidence_dir: str
    keystore_path: str
    manifest_path: str
    federation_secret_path: str
    pairing_evidence_path: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            **asdict(self),
            "quorum": asdict(self.quorum),
        }


class KbtcKoresafeFederationProvisioner:
    """Provision KoreSafe KBTC signer #2 and update federation material."""

    def __init__(
        self,
        *,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
        vault_id: str = DEFAULT_VAULT_ID,
        threshold: int = DEFAULT_THRESHOLD,
        total_keys: int = DEFAULT_TOTAL_KEYS,
    ) -> None:
        if _EthAccount is None:
            raise KoreSafeProvisioningError(f"eth_account required: {_IMPORT_ERROR!r}")
        self._env = dict(env) if env is not None else dict(os.environ)
        self._hmac_key = load_hmac_key_from_env(self._env)
        if not self._hmac_key:
            raise KoreSafeProvisioningError("LICK HMAC key missing (fail-closed)")
        self._evidence_root = evidence_root or (
            evidence_dir(self._env) / "koresafe_kbtc_federation"
        )
        self._evidence_root.mkdir(parents=True, exist_ok=True)
        self._vault_id = vault_id
        self._threshold = threshold
        self._total_keys = total_keys
        # Reuse sovereign authority gate from standard KoreSafe provisioner.
        self._base = KoreSafeWalletProvisioner(
            evm_chains={},
            include_tron=False,
            env=self._env,
            evidence_root=self._evidence_root,
        )

    def load_existing_pubkeys(self) -> List[str]:
        raw = (
            self._env.get("KOREBTC_FEDERATION_PUBKEYS", "").strip()
            or self._env.get("KOREBTC_EXISTING_PUBKEYS", "").strip()
        )
        return parse_pubkey_csv(raw)

    def provision(
        self,
        *,
        existing_pubkeys: Optional[Sequence[str]] = None,
        force_new_signer: bool = False,
    ) -> KbtcKoresafeProvisionResult:
        from korenet_infrastructure.godmode.godmode_supervisor import (
            assert_sovereign_authority,
        )

        authority = assert_sovereign_authority(env=self._env)
        created_at = utcnow()

        existing = list(existing_pubkeys or self.load_existing_pubkeys())
        if force_new_signer or not existing:
            account = _EthAccount.create()
        else:
            # Still create a fresh signer for the second key unless only one exists.
            account = _EthAccount.create()

        private_bytes = bytes(account.key)
        compressed = derive_compressed_secp256k1_pubkey_hex(private_bytes)
        pubkeys_csv, pubkeys_list = merge_federation_pubkeys(
            existing,
            compressed,
            total_keys=self._total_keys,
        )
        quorum = FederationQuorum.derive(
            [bytes.fromhex(pk) for pk in pubkeys_list],
            min(self._threshold, len(pubkeys_list)),
        )

        kore_id = f"KOREID-{CHAIN_SLUG}-FED-{uuid.uuid4().hex[:12].upper()}"
        wallet_evidence = {
            "kore_id": kore_id,
            "chain": CHAIN_SLUG,
            "address_type": "KBTC_SIGNET",
            "compressed_pubkey_hex": compressed,
            "federation_role": "signer",
            "vault_id": self._vault_id,
            "paired_vault_id": self._vault_id,
            "created_at": created_at,
            "authority": authority.to_canonical_dict(),
        }
        ev_sha = canonical_sha256(wallet_evidence)
        ev_sig = lick_sign(self._hmac_key, ev_sha, wallet_evidence)

        info = f"koresafe/{CHAIN_SLUG}/{kore_id}".encode("utf-8")
        keystore_entry = {
            "chain": CHAIN_SLUG,
            "kore_id": kore_id,
            "address_type": "KBTC_SIGNET",
            "compressed_pubkey_hex": compressed,
            "encrypted_private_key": _encrypt_private_key(
                self._hmac_key, private_bytes, info
            ),
            "evidence_sha256": ev_sha,
            "evidence_signature_hex": ev_sig,
            "created_at": created_at,
        }

        keystore_path = self._evidence_root / "keystore.json"
        manifest_path = self._evidence_root / "manifest.json"
        keystore_blob = {
            "version": "koresafe-kbtc-federation-v1",
            "created_at": created_at,
            "authority": authority.to_canonical_dict(),
            "entries": [keystore_entry],
            "federation_pubkeys": pubkeys_list,
            "threshold": self._threshold,
        }
        manifest_blob = {
            "version": "koresafe-kbtc-federation-manifest-v1",
            "created_at": created_at,
            "wallet": {
                **wallet_evidence,
                "evidence_sha256": ev_sha,
                "evidence_signature_hex": ev_sig,
            },
            "federation_pubkeys": pubkeys_list,
            "quorum": asdict(quorum),
        }
        KoreSafeWalletProvisioner._atomic_write_json(keystore_path, keystore_blob)
        KoreSafeWalletProvisioner._atomic_write_json(manifest_path, manifest_blob)

        federation_secret_path = self._evidence_root / "korebtc-federation-secret.json"
        secret_payload = {
            "pubkeys": pubkeys_csv,
            "threshold": str(self._threshold),
            "KOREBTC_FEDERATION_PUBKEYS": pubkeys_csv,
            "KOREBTC_FEDERATION_THRESHOLD": str(self._threshold),
        }
        federation_secret_path.write_text(
            json.dumps(secret_payload, indent=2, sort_keys=True)
        )

        pairing_path = self._evidence_root / "vault_pairing.json"
        pairing = {
            "vault_id": f"{self._vault_id}-KORESAFE-FED-SIGNER",
            "paired_vault_id": self._vault_id,
            "vault_type": "KOREBTC_SOVEREIGN",
            "kore_id": kore_id,
            "koresafe_chain": CHAIN_SLUG,
            "federation_signer_index": pubkeys_list.index(compressed),
            "compressed_pubkey_hex": compressed,
            "signet_challenge_hex": quorum.signet_challenge_hex,
            "created_at": created_at,
            "lick_signature_hex": ev_sig,
        }
        pairing_path.write_text(json.dumps(pairing, indent=2, sort_keys=True))

        logger.info(
            "koresafe kbtc: provisioned signer %s pubkey_prefix=%s federation_keys=%d keys",
            kore_id,
            compressed[:16],
            len(pubkeys_list),
        )

        return KbtcKoresafeProvisionResult(
            wallet_kore_id=kore_id,
            compressed_pubkey_hex=compressed,
            federation_pubkeys_csv=pubkeys_csv,
            federation_pubkeys=pubkeys_list,
            threshold=self._threshold,
            quorum=quorum,
            vault_id=self._vault_id,
            paired_vault_id=self._vault_id,
            evidence_dir=str(self._evidence_root),
            keystore_path=str(keystore_path),
            manifest_path=str(manifest_path),
            federation_secret_path=str(federation_secret_path),
            pairing_evidence_path=str(pairing_path),
        )


def federation_secret_b64_fields(pubkeys_csv: str, threshold: int) -> Dict[str, str]:
    """K8s secret.data fields (base64) for ``korebtc-federation`` / ``kbtcnode-federation``."""
    return {
        "pubkeys": base64.b64encode(pubkeys_csv.encode("utf-8")).decode("ascii"),
        "threshold": base64.b64encode(str(threshold).encode("utf-8")).decode("ascii"),
        "KOREBTC_FEDERATION_PUBKEYS": base64.b64encode(
            pubkeys_csv.encode("utf-8")
        ).decode("ascii"),
        "KOREBTC_FEDERATION_THRESHOLD": base64.b64encode(
            str(threshold).encode("utf-8")
        ).decode("ascii"),
    }


__all__ = [
    "KbtcKoresafeFederationProvisioner",
    "KbtcKoresafeProvisionResult",
    "derive_compressed_secp256k1_pubkey_hex",
    "federation_secret_b64_fields",
    "merge_federation_pubkeys",
    "parse_pubkey_csv",
]

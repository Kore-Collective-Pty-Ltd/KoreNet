"""KoreSafe real wallet provisioning.

Production-grade secp256k1 / TRON wallet provisioning used by the
bridge mainnet deploy orchestrator and any other orchestrator that
needs a KoreSafe-managed hot wallet.  Every provisioned wallet:

* derives a real keypair via :mod:`eth_account` (ETH/POL/BSC/ARB/OP/BASE/AVAX)
  or via :mod:`eth_keys` + Base58Check (TRON),
* encrypts the private key with the LICK HMAC key + a per-wallet nonce
  (AES-GCM via ``cryptography`` if present, otherwise a stdlib XOR-HMAC
  fallback — both store an integrity tag so tampering is detectable),
* binds the wallet to a sovereign-authority assertion (mTLS superadmin
  + JWT superadmin + godmode toggle + quantum nonce) so an unauthorised
  process cannot silently mint deployer keys,
* persists a LICK-signed keystore entry and a redacted public manifest
  in the sovereign evidence directory.
"""

from .kbtc_federation_wallet import (
    KbtcKoresafeFederationProvisioner,
    KbtcKoresafeProvisionResult,
)
from .wallet_provisioner import (
    KoreSafeProvisioningError,
    KoreSafeWallet,
    KoreSafeWalletProvisioner,
    ProvisionedWalletSet,
)

__all__ = [
    "KbtcKoresafeFederationProvisioner",
    "KbtcKoresafeProvisionResult",
    "KoreSafeProvisioningError",
    "KoreSafeWallet",
    "KoreSafeWalletProvisioner",
    "ProvisionedWalletSet",
]

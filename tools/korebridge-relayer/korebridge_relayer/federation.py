"""Federation signing abstraction.

The bridge contracts verify an M-of-N quorum of SIGNER_ROLE ECDSA
signatures over ``toEthSignedMessageHash(digest)``. This module produces
that quorum.

- LocalFederationSigner: signs with private keys held in the process. For
  development / single-operator test corridors ONLY. Never put production
  federation keys in one process.
- RemoteFederationSigner: delegates to an external quorum/HSM service. This
  is the production integration point; the relayer never holds the full set
  of federation keys.
"""
from __future__ import annotations

import abc

import requests
from eth_account import Account
from eth_account.messages import encode_defunct


class FederationSigner(abc.ABC):
    """Returns at least ``threshold`` distinct-signer signatures for a digest."""

    def __init__(self, threshold: int) -> None:
        self.threshold = threshold

    @abc.abstractmethod
    def sign(self, digest: bytes) -> list[bytes]:
        ...


class LocalFederationSigner(FederationSigner):
    def __init__(self, private_keys: list[str], threshold: int) -> None:
        super().__init__(threshold)
        # Deduplicate by resulting signer address; keep deterministic order.
        seen: set[str] = set()
        self._keys: list[str] = []
        for key in private_keys:
            addr = Account.from_key(key).address
            if addr not in seen:
                seen.add(addr)
                self._keys.append(key)
        if len(self._keys) < threshold:
            raise ValueError(
                f"local federation has {len(self._keys)} distinct signers but threshold is {threshold}"
            )

    def sign(self, digest: bytes) -> list[bytes]:
        message = encode_defunct(primitive=digest)
        signatures: list[bytes] = []
        for key in self._keys[: self.threshold]:
            signed = Account.sign_message(message, private_key=key)
            signatures.append(bytes(signed.signature))
        return signatures


class RemoteFederationSigner(FederationSigner):
    """Delegates to the korebridge-federation-signer quorum service.

    This is the production path: the relayer never holds the federation keys.
    The signer service (Tools/korebridge-federation-signer) implements the
    contract:
      POST {url}/sign  body: {"digest": "0x..."}  (bearer token when configured)
      200 -> {"signatures": ["0x..", "0x..", ...]}
    It signs over toEthSignedMessageHash(digest) with distinct authorized
    SIGNER_ROLE keys and returns them sorted by signer address ascending. The
    relayer validates only that >= threshold signatures came back.
    """

    def __init__(self, url: str, threshold: int, token: str | None = None, timeout_s: int = 20) -> None:
        super().__init__(threshold)
        self._url = url.rstrip("/")
        self._token = token
        self._timeout_s = timeout_s

    def sign(self, digest: bytes) -> list[bytes]:
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        resp = requests.post(
            f"{self._url}/sign",
            json={"digest": "0x" + digest.hex()},
            headers=headers,
            timeout=self._timeout_s,
        )
        resp.raise_for_status()
        payload = resp.json()
        raw = payload.get("signatures", [])
        sigs = [bytes.fromhex(s[2:] if s.startswith("0x") else s) for s in raw]
        if len(sigs) < self.threshold:
            raise RuntimeError(
                f"remote signer returned {len(sigs)} signatures, need >= {self.threshold}"
            )
        return sigs


def build_signer(
    mode: str,
    threshold: int,
    *,
    local_keys: list[str] | None = None,
    remote_url: str | None = None,
    remote_token: str | None = None,
) -> FederationSigner:
    if mode == "local":
        return LocalFederationSigner(local_keys or [], threshold)
    if mode == "remote":
        if not remote_url:
            raise ValueError("remote signer mode requires a URL")
        return RemoteFederationSigner(remote_url, threshold, token=remote_token)
    raise ValueError(f"unknown federation mode: {mode}")

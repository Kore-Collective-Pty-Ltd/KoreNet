"""KoreBridge federation signer service.

A real M-of-N ECDSA quorum signer for the KoreBridge lock/mint corridor. It
produces the same signatures the bridge contracts verify: an ECDSA signature
over toEthSignedMessageHash(digest) (EIP-191 personal-sign over the 32-byte
bridge digest computed by the relayer).

Two modes:
  - "keys"   : the service holds N SIGNER_ROLE keys directly and returns
               >= threshold signatures. For single-operator / dev corridors.
  - "quorum" : the service holds no keys; it fans out the digest to N
               independent signer nodes (each a "keys"-mode instance holding a
               single key, ideally HSM-backed) and aggregates >= threshold
               distinct-signer signatures. This is the production topology.

The service is fail-closed: it refuses to start without a valid key set (keys
mode) or node set (quorum mode), and refuses to answer when it cannot reach a
quorum.
"""

__all__ = ["__version__"]

__version__ = "1.0.0"

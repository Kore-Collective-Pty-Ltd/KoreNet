# KoreBridge Federation Signer

Real M-of-N ECDSA quorum signer for the KoreBridge lock/mint corridor. This is
the service the relayer's `RemoteFederationSigner` talks to. It is not a stub:
it produces the exact signatures the bridge contracts verify.

## What it signs

Each signature is an ECDSA signature over `toEthSignedMessageHash(digest)` —
i.e. `encode_defunct(primitive=digest)` — where `digest` is the 32-byte bridge
digest computed by the relayer (`korebridge_relayer/digests.py`). On-chain the
bridge verifies these with `ECDSA.recover(toEthSignedMessageHash(digest), sig)`
and counts distinct authorized `SIGNER_ROLE` addresses against the threshold.

Signatures are returned **sorted by recovered signer address ascending**, which
is what strict M-of-N verifiers require (prevents duplicate-signer bypass) and
keeps output deterministic.

## Modes

- **keys** — the service holds N signer keys (one secret per env var, sourced
  from Key Vault) and returns `>= threshold` signatures itself. Use for
  single-operator / dev corridors.
- **quorum** — the service holds no keys; it fans the digest out to N
  independent signer **nodes** (each a `keys`-mode instance holding a single,
  ideally HSM-backed, key) and aggregates `>= threshold` distinct-signer
  signatures. This is the production topology: no single process ever holds the
  full key set.

## HTTP contract

```
GET  /health -> {"status":"ok","mode":...,"threshold":M}
GET  /ready  -> readiness (keys loaded / nodes configured)
POST /sign   -> body {"digest":"0x<32 bytes>"}
              returns {"signatures":["0x..",...],"signers":["0x..",...],"threshold":M}
```

`POST /sign` requires `Authorization: Bearer <FEDERATION_SIGNER_TOKEN>` unless
`FEDERATION_SIGNER_AUTH_DISABLED=true` (dev only).

## Fail-closed posture

- Refuses to start (exit 2) without `FEDERATION_THRESHOLD`.
- Refuses to start without `FEDERATION_SIGNER_TOKEN` unless auth is explicitly
  disabled for dev.
- `keys` mode refuses to start if distinct signers < threshold.
- `quorum` mode refuses to start if nodes < threshold, and returns `502` if it
  cannot collect a quorum at request time.
- Rejects any digest that is not exactly 32 bytes (`400`).

## Run

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in from Key Vault
export $(grep -v '^#' .env | xargs)   # or use your secret loader
python -m korebridge_federation_signer
```

Point the relayer at it:

```bash
export KOREBRIDGE_FEDERATION_MODE=remote
export KOREBRIDGE_FEDERATION_REMOTE_URL=http://korebridge-federation-signer
export KOREBRIDGE_FEDERATION_REMOTE_TOKEN=<FEDERATION_SIGNER_TOKEN>
```

## Test

```bash
pip install -r requirements.txt pytest
pytest tests/ -v
```

The HTTP-contract test is skipped automatically if `fastapi.testclient`
(httpx) is unavailable; the signing/recovery/dedup/config tests always run.

## Production wiring (operational, not code)

These are deployment inputs the code reads and fails closed without:

1. Provision the `korebridge-federation` secret with `threshold`, `inbound-token`,
   and `signer-key-1..N` (keys mode) — ideally each key in its own HSM/Key Vault
   and run in `quorum` mode with one key per node.
2. Grant each signer address `SIGNER_ROLE` on the `EscrowVault` (source) and
   `LockMintBridge` (dest) contracts.
3. Deploy `deploy/k8s/korebridge-federation-signer.yaml`.

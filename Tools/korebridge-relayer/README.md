# KoreBridge Relayer (PR-8)

Real on-chain submission component for the Kore lock/mint bridge corridor. It is
the missing piece referenced by
`KoreBridge.Module/Services/CrossChainOrchestrationService.cs`, which deliberately
**refuses to fabricate transaction hashes** and instead requires a real
`source_tx_hash`. This relayer produces those real transactions.

## What it does

```
SOURCE chain (EscrowVault)                 DESTINATION chain (LockMintBridge)
  user: lockERC20 / lockNative  ??emit Locked???
                                               ?
                                   relayer: collect M-of-N federation
                                   signatures over mintDigest, then
                                   call mintFromLock(...)  ??emit MintedFromLock
                                               ?  (WrappedAsset minted to recipient)
  user: burnForUnlock  ???????????????????????
        ??emit BurnForUnlock???
                              ?
   relayer: collect signatures over releaseDigest,
   call releaseFromBurn(...)  ??emit Released (escrow returned to user)
```

The relayer:
1. Watches `EscrowVault.Locked` on the source chain and submits
   `LockMintBridge.mintFromLock` on the destination chain.
2. Watches `LockMintBridge.BurnForUnlock` on the destination chain and submits
   `EscrowVault.releaseFromBurn` on the source chain.
3. Computes the exact on-chain `mintDigest` / `releaseDigest` off-chain
   (`digests.py`) and collects an M-of-N federation signature quorum
   (`federation.py`).
4. Is idempotent via the on-chain `consumedLocks` / `releasedBurns` maps and a
   persisted block cursor (`KOREBRIDGE_STATE_PATH`).

## Safety posture (fail-closed)

- **Refuses to start** without complete configuration (`config.py`).
- **DRY_RUN by default** ù it logs the mint/release it *would* submit and never
  broadcasts a transaction until `KOREBRIDGE_DRY_RUN=false` is set explicitly.
- **No private keys baked in** ù relayer + federation keys come from secrets.
- **Production federation = `RemoteFederationSigner`**: the relayer never holds
  the full set of SIGNER_ROLE keys; it delegates to a quorum/HSM service. The
  in-process `LocalFederationSigner` is dev-only.

## Run

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in REQUIRED values
set -a && . ./.env && set +a
python -m korebridge_relayer
```

## Test

```bash
pip install -r requirements.txt pytest
PYTHONPATH=. pytest tests/ -v
```

The tests are self-contained (no chain): they verify digest-encoding stability
and that locally produced federation signatures recover to the signing address
under the same EIP-191 scheme the contracts verify with.

## Remaining operational wiring (not code)

- Deploy `EscrowVault` (source) + `LockMintBridge` + `WrappedAsset` (dest) and
  set their addresses in `korebridge-relayer-secrets`.
- Grant the relayer account `RELAYER_ROLE` on both contracts.
- Stand up the federation quorum signer service (or, dev only, provide local keys).
- Register each bridged asset on the destination bridge (`registerAsset`) and
  enable it on the source vault (`setAssetEnabled`).
- Provide real RPC URLs (e.g. Infura for mainnet) via the secret.
- Flip `KOREBRIDGE_DRY_RUN=false` once the corridor is verified end-to-end on a
  testnet.

# KoreChain Anchoring Operations Runbook

## KoreNet Signing Pack Governance Document Anchoring

This runbook documents the complete process for anchoring KoreNet Signing Pack governance documents on KoreChain, including hash computation, contract deployment, anchoring, and verification.

## Overview

The KoreChain anchoring system provides immutable, cryptographic proof that the KoreNet Signing Pack governance documents existed in their exact form at a specific point in time. This is achieved by:

1. Computing SHA-256 hashes of each governance document
2. Computing a root hash from the sorted, concatenated document hashes
3. Deploying the KoreChainNotary smart contract to KoreChain
4. Calling `anchorDocumentSet()` to record the root hash on-chain
5. Verifying the anchoring by recomputing hashes and querying the contract

## Prerequisites

### Software Requirements

- Node.js 18+ and npm
- Python 3.8+
- Git

### Environment Setup

```bash
cd Infrastructure/korechain-anchoring
npm install
```

### Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

Required variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `KORECHAIN_RPC_URL` | KoreChain mainnet RPC endpoint | `https://rpc.korenet.cloud` |
| `KORECHAIN_TESTNET_RPC_URL` | KoreChain testnet RPC endpoint | `https://testnet-rpc.korenet.cloud` |
| `KORECHAIN_DEPLOYER_KEY` | Private key for deployer account | `0x...` (never commit!) |
| `KORECHAIN_NOTARY_ADDRESS` | Deployed contract address | `0x...` (set after deployment) |
| `META_JSON_CID` | IPFS CID for metadata JSON | `ipfs://Qm...` |

## Step 1: Compute Hashes & Root Hash

### Using Python Script

```bash
# Compute and verify hashes
python3 scripts/compute_root_hash.py \
  --spec config/KoreNet_SigningPack_KoreChain_AnchorSpec.json \
  --documents-dir documents

# Output results to JSON
python3 scripts/compute_root_hash.py \
  --spec config/KoreNet_SigningPack_KoreChain_AnchorSpec.json \
  --documents-dir documents \
  --output-json computed_root_hash.json
```

### Expected Output

```
============================================================
KoreNet Signing Pack Root Hash Computation
============================================================

Spec file: config/KoreNet_SigningPack_KoreChain_AnchorSpec.json
Documents directory: documents

Anchor Set: KoreNet_Signing_Pack
Generated: 2025-12-07T05:15:42.192228Z
Documents in spec: 4

------------------------------------------------------------
Document Hash Verification
------------------------------------------------------------

[VERIFIED] KoreNet_Regulator_Filing_Edition.pdf
  SHA-256: 6ab678a1ce807362c36130ed8d82978d68b47d97ff8a188f390b1e8ef41b6cb2

[VERIFIED] KoreNet_Signing_IMAX_Edition.pdf
  SHA-256: e48760bda99bcd9d2304aec5fb353f09d082e4dbf43568e850ad59ad2904f9dc

[VERIFIED] KoreNet_Signing_Pack_Upgraded.pdf
  SHA-256: 028eaff6a4dbc80736f1914bf11da8964ff9546ba2becb60f4191c9ef6d73bd4

[VERIFIED] KoreNet_Sovereign_Ceremony_Totality_Edition.pdf
  SHA-256: 6ad8f9fb79cbba35ae2ccb11bee2eda18d03170f11f5fd90312ac9cc49c6de54

------------------------------------------------------------
Root Hash Computation
------------------------------------------------------------

Sorted document order:
  1. KoreNet_Regulator_Filing_Edition.pdf
  2. KoreNet_Signing_IMAX_Edition.pdf
  3. KoreNet_Signing_Pack_Upgraded.pdf
  4. KoreNet_Sovereign_Ceremony_Totality_Edition.pdf

Root Hash (0x): 0x<computed_hash>
```

### Root Hash Algorithm

```
rootHash = SHA256(
  concat(
    bytes.fromhex(sha256_doc1),
    bytes.fromhex(sha256_doc2),
    bytes.fromhex(sha256_doc3),
    bytes.fromhex(sha256_doc4)
  )
)
```

Where documents are sorted alphabetically by `file_name`.

## Step 2: Deploy KoreChainNotary Contract

### Compile Contract

```bash
npx hardhat compile
```

### Deploy to Testnet (Recommended First)

```bash
npx hardhat run scripts/deployKoreChainNotary.ts --network korechain_testnet
```

### Deploy to Mainnet

```bash
npx hardhat run scripts/deployKoreChainNotary.ts --network korechain
```

### Expected Output

```
============================================================
KoreChainNotary Deployment
============================================================

Network: korechain
Chain ID: 7777

Deployer: 0x...
Balance: 0.0 ETH

------------------------------------------------------------
Deploying KoreChainNotary...
------------------------------------------------------------

Waiting for deployment transaction...

============================================================
Deployment Successful!
============================================================

Contract Address: 0x...
Deployer Address: 0x...
Network: korechain (Chain ID: 7777)
Block Number: 12345
Transaction Hash: 0x...
Gas Used: 456789
Deployed At: 2025-12-07T05:30:00.000Z

Deployment info saved to: deployments/KoreChainNotary_korechain_7777.json
```

### Post-Deployment

Update `.env` with the deployed contract address:

```bash
KORECHAIN_NOTARY_ADDRESS=0x<deployed_address>
```

## Step 3: Anchor Document Set

### Execute Anchoring

```bash
# Using environment variables
npx hardhat run scripts/anchorDocumentSet.ts --network korechain

# Or for testnet
npx hardhat run scripts/anchorDocumentSet.ts --network korechain_testnet
```

### Expected Output

```
============================================================
KoreChainNotary Anchoring
============================================================

Anchor Set: KoreNet_Signing_Pack
Generated: 2025-12-07T05:15:42.192228Z
Documents: 4

------------------------------------------------------------
Computing Root Hash
------------------------------------------------------------

Root Hash: 0x<computed_hash>

Network: korechain (Chain ID: 7777)
Contract: 0x...
Signer: 0x...

------------------------------------------------------------
Submitting Anchoring Transaction
------------------------------------------------------------

Calling anchorDocumentSet with:
  rootHash:    0x<computed_hash>
  refId:       KORENET_SIGNING_PACK_TOTALITY
  metaJsonCid: ipfs://<CID>

Transaction submitted: 0x...
Waiting for confirmation...

============================================================
Anchoring Successful!
============================================================

Transaction Hash: 0x...
Block Number: 12346
Root Hash: 0x...
Reference ID: KORENET_SIGNING_PACK_TOTALITY
Meta JSON CID: ipfs://<CID>
Anchored By: 0x...
Anchored At: 2025-12-07T05:35:00.000Z

Anchoring result saved to: anchorings/anchoring_KORENET_SIGNING_PACK_TOTALITY_1733556900000.json
```

## Step 4: Verify Anchoring

### Run Verification Client

```bash
# Using default paths
node verification/verify-anchoring.js \
  --contract 0x<contract_address>

# With custom documents directory
node verification/verify-anchoring.js \
  --contract 0x<contract_address> \
  --documents-dir documents \
  --rpc https://rpc.korenet.cloud

# Using spec file
node verification/verify-anchoring.js \
  --contract 0x<contract_address> \
  --spec config/KoreNet_SigningPack_KoreChain_AnchorSpec.json
```

### Expected Output (Success)

```
============================================================
KoreNet Signing Pack Anchoring Verification
============================================================

Contract: 0x...
RPC URL: https://rpc.korenet.cloud
Reference ID: KORENET_SIGNING_PACK_TOTALITY

Loading spec from: config/KoreNet_SigningPack_KoreChain_AnchorSpec.json

Documents from spec (4):
  1. KoreNet_Regulator_Filing_Edition.pdf
     SHA-256: 6ab678a1ce807362c36130ed8d82978d68b47d97ff8a188f390b1e8ef41b6cb2
  ...

────────────────────────────────────────────────────────────
Computing Root Hash
────────────────────────────────────────────────────────────

Computed Root Hash: 0x...

────────────────────────────────────────────────────────────
Querying KoreChain
────────────────────────────────────────────────────────────

Querying latestRootByRefId("KORENET_SIGNING_PACK_TOTALITY")...
Anchored Root Hash: 0x...

============================================================
Verification Results
============================================================

============================================================
  KoreNet Signing Pack is successfully anchored on KoreChain.
============================================================

Anchor Details:
  Root Hash:     0x...
  Reference ID:  KORENET_SIGNING_PACK_TOTALITY
  Meta JSON CID: ipfs://...
  Anchored At:   2025-12-07T05:35:00.000Z
  Anchored By:   0x...
```

## Re-Anchoring Process

If a new version of the Signing Pack is created:

### 1. Update Documents

Place new PDF files in the `documents/` directory.

### 2. Update Anchor Specification

Edit `config/KoreNet_SigningPack_KoreChain_AnchorSpec.json`:

```json
{
  "anchor_set": "KoreNet_Signing_Pack",
  "generated_utc": "<new_timestamp>",
  "documents": [
    {
      "file_name": "NewDocument.pdf",
      "sha256": "<computed_sha256>",
      "type": "pdf",
      "anchoring_purpose": "KoreNet Signing Pack Governance Document"
    }
  ]
}
```

### 3. Compute New Root Hash

```bash
python3 scripts/compute_root_hash.py \
  --spec config/KoreNet_SigningPack_KoreChain_AnchorSpec.json \
  --documents-dir documents
```

### 4. Anchor New Version

The same contract can anchor multiple document sets. Each anchoring updates `latestRootByRefId` for the given `refId`:

```bash
npx hardhat run scripts/anchorDocumentSet.ts --network korechain
```

### 5. Verify New Anchoring

```bash
node verification/verify-anchoring.js --contract 0x<address>
```

## Troubleshooting

### Hash Mismatch

If document hashes don't match the specification:

1. Ensure you're using the exact same PDF files
2. Check for any modifications (even metadata changes affect hash)
3. Re-download original documents if necessary

### Contract Query Fails

1. Verify contract address is correct
2. Check RPC URL is accessible
3. Ensure contract is deployed on the correct network

### Transaction Fails

1. Check deployer account has sufficient balance (if not gasless)
2. Verify private key is correct
3. Check network connectivity

## File Structure

```
Infrastructure/korechain-anchoring/
├── contracts/
│   └── KoreChainNotary.sol          # Smart contract
├── scripts/
│   ├── compute_root_hash.py         # Python hash computation
│   ├── deployKoreChainNotary.ts     # Deployment script
│   └── anchorDocumentSet.ts         # Anchoring script
├── verification/
│   └── verify-anchoring.js          # Verification client
├── config/
│   └── KoreNet_SigningPack_KoreChain_AnchorSpec.json
├── documents/
│   ├── KoreNet_Signing_Pack_Upgraded.pdf
│   ├── KoreNet_Signing_IMAX_Edition.pdf
│   ├── KoreNet_Regulator_Filing_Edition.pdf
│   └── KoreNet_Sovereign_Ceremony_Totality_Edition.pdf
├── deployments/                      # Generated deployment info
├── anchorings/                       # Generated anchoring records
├── hardhat.config.ts
├── package.json
├── tsconfig.json
├── .env.example
└── README_KoreChain_Anchoring.md    # This file
```

## Security Considerations

1. **Never commit private keys** - Use environment variables or secure key management
2. **Verify document integrity** - Always verify hashes before anchoring
3. **Use testnet first** - Test the entire flow on testnet before mainnet
4. **Backup deployment info** - Keep records of contract addresses and transaction hashes
5. **Multi-signature** - Consider using multi-sig for production anchoring

## Support

For issues or questions, contact the KoreNet infrastructure team or refer to the KoreNet documentation.

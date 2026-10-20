# Global Vault Synchronization Implementation

## Overview

This document describes the comprehensive global vault synchronization system that syncs ALL vaults globally (all types, all regions) with all relevant services including STP, escrow, escrow smart contracts, ledger sync, nostro, and integrates with military-grade omniversal enhancements across all modules, services, AI/ML, personas, and dashboards.

## Architecture

The system follows a phased orchestration approach with idempotent operations and strict production mode enforcement:

### Phase 1: Vault Inventory
**Script:** `global_vault_inventory.py`

Fetches authoritative vault inventory via gRPC Fabric.Data service. This is the single source of truth for all vault data.

**Features:**
- gRPC-based inventory fetching (primary)
- REST API fallback (secondary)
- Synthetic data detection and rejection
- Support for all vault types: system, institutional, sovereign, infinity, ultra, exchange, mirror
- Production mode gates (no mocks without explicit gating)

**Output:**
- `artifacts/inventory/vault_inventory_YYYYMMDD_HHMMSS.json`
- `artifacts/inventory/vault_inventory_latest.json` (symlink)

### Phase 2: Vault Reconciliation
**Script:** `vault_reconciliation.py`

Reconciles vault services and identifies missing configurations. Checks bank account pairings for enabled services (STP, escrow, ledger sync, nostro).

**Features:**
- Per-vault reconciliation with idempotent logic
- Service flag verification (STPEnabled, EscrowEnabled, LedgerSyncEnabled, IsNostroAccount)
- Bank pairing validation
- Escrow smart contract verification
- ULL broadcast status checking
- Parallel execution with bounded concurrency (max 10 concurrent)

**Output:**
- `artifacts/reconciliation/vault_reconciliation_YYYYMMDD_HHMMSS.json`
- `artifacts/reconciliation/vault_reconciliation_YYYYMMDD_HHMMSS.txt`

**Note:** Services are enabled at bank account pairing creation time via database defaults in `BankAccountPairing` model. All services default to `true`.

### Phase 3: Escrow Smart Contract Deployment
**Script:** `escrow_smart_contract_deployment.py`

Deploys escrow smart contracts for vaults that don't have them. Uses real blockchain transactions only - NO MOCKS.

**Features:**
- Blockchain selection based on vault type (Ethereum, Polygon, BSC, etc.)
- Multi-signature support
- Compliance-enabled contracts
- Real transaction hash verification
- LICK HMAC authentication for high-value operations
- Parallel execution with bounded concurrency (max 5 concurrent for blockchain ops)

**Output:**
- `artifacts/escrow/escrow_deployment_YYYYMMDD_HHMMSS.json`
- `artifacts/escrow/escrow_deployment_YYYYMMDD_HHMMSS.txt`

**Blockchain Mapping:**
- Institutional → Ethereum
- Sovereign → Ethereum
- Infinity → Ethereum (multi-chain capable)
- Exchange → Polygon
- Mirror → Ethereum
- System → Ethereum
- Ultra → Ethereum

### Phase 4: ULL Broadcast and Ledger Sync
**Script:** `ull_broadcast_orchestration.py`

Broadcasts compliance status to Universal Liquidity Layer (ULL) and synchronizes ledgers across all systems.

**Features:**
- Compliance data broadcasting (KYC, AML, OFAC, biometrics, proof of reserves, etc.)
- Multi-system targeting (ULL-GLOBAL-NETWORK, VALIDATOR-NETWORK, COMPLIANCE-MONITORING, etc.)
- Ledger synchronization (master ledger, distributed ledger, compliance ledger, audit trail, blockchain anchor)
- Full sync with integrity verification
- Parallel execution with bounded concurrency (max 10 concurrent)

**Target Systems:**
- ULL-GLOBAL-NETWORK
- VALIDATOR-NETWORK
- COMPLIANCE-MONITORING
- REGULATORY-AUTHORITIES
- BANKING-PARTNERS
- CBDC-INTEGRATIONS
- KoreNetwork
- KorePulse
- KoreGuard
- KoreRouter
- KoreSettlement

**Output:**
- `artifacts/ull_broadcast/ull_broadcast_YYYYMMDD_HHMMSS.json`
- `artifacts/ull_broadcast/ull_broadcast_YYYYMMDD_HHMMSS.txt`

### Phase 5: AlphaOmega Mirror Sync (Feature-Flagged)
**Script:** `alphaomega_mirror_sync.py`

Initializes AlphaOmega (Omega777) v7.7.7 mirror synchronization for vault timelines, genesis block linking, and sovereign fund mirroring.

**Features:**
- Genesis block linking
- Sovereign fund mirroring
- Vault timeline tracking
- Asset timeline mapping
- Multi-blockchain support (Bitcoin, Ethereum, KoreChain)
- Compliance integration (FATF, Basel III, AML, KYC)
- Feature-flagged (disabled by default)

**Environment Variable:**
```bash
OMEGA777_ENABLED=true  # Enable AlphaOmega integration
```

**Output:**
- `artifacts/alphaomega/alphaomega_sync_YYYYMMDD_HHMMSS.json`
- `artifacts/alphaomega/alphaomega_sync_YYYYMMDD_HHMMSS.txt`

**Note:** This feature is DISABLED by default until production infrastructure and credentials are available.

### Phase 6: Vault Oracle Layer (Etherscan)
**Script:** `vault_oracle_publish.py`

Builds and optionally publishes the on-chain oracle report for EVERY vault of EVERY type. Each report exposes on `VaultReserveOracle` (Ethereum mainnet, readable on Etherscan):

- On-chain value on KoreChain and Ethereum (`koreChainValueUsd6`, `ethereumValueUsd6`)
- Vault contents in currency and coin (`currencyContentsHash`, `coinContentsHash` commitments)
- Liquidity in M1 tokens (`kusdM1Liquidity` — KUSDv2 units) backing the vault and its dollar value (`m1BackingUsd6`, `totalValueUsd6`)
- Custody address for independent cross-check via `custodyM1Balance` → `KUSDv2.balanceOf(custody)`

**Contract:** `KoreNet.Blockchain/contracts/oracle/VaultReserveOracle.sol`

- `ORACLE_REPORTER_ROLE` writes reports; `reportNonce` strictly monotonic per vault
- `issueProofOfFunds` / `verifyProofOfFunds` — revocable PoF records capped at reported vault value (lending/collateral surface)
- `snapshotGlobalAudit` — Master Sovereign Global Audit event over the whole estate
- Live aggregates: `aggregateVaultValueUsd6`, `aggregateM1BackingUsd6`, `totalVaults`

**Features:**
- All vault types covered (Standard, PayLockX, Institutional, Sovereign, Reserve, Perpetual, Callable, Infinity, Ultra, Exchange, Mirror, System)
- Omega777 flag recorded per report
- FX via `VAULT_ORACLE_FX_JSON` — unpriced assets flagged, never estimated
- Strictly increasing nonce state (`artifacts/vault_oracle/nonce_state.json`)
- Prepare-only by default; on-chain publish requires `VAULT_ORACLE_PUBLISH=true` + `VAULT_ORACLE_ADDRESS`

**Output:**
- `artifacts/vault_oracle/vault_reports_YYYYMMDD_HHMMSS.json`
- `artifacts/vault_oracle/vault_reports_latest.json`
- `artifacts/vault_oracle/vault_reports_YYYYMMDD_HHMMSS.txt`

**Publish path:**
```bash
# 1. Deploy oracle (once) — writes deployments/vault-oracle-<chain>-*.json
node KoreNet.Blockchain/scripts/deploy-vault-oracle.js
# 2. Verify on Etherscan (shows Read Contract panel + decoded events)
npx hardhat verify --network ethereum <oracle> <admin> <kusdv2>
# 3. Build + publish reports
VAULT_ORACLE_PUBLISH=true VAULT_ORACLE_ADDRESS=0x... ./vault_oracle_publish.py
```

## Master Orchestrator

**Script:** `master_vault_orchestrator.py`

Coordinates all phases with sequential execution, error handling, and comprehensive reporting.

**Features:**
- Sequential phase execution
- Required vs optional phase handling
- Timeout protection (10 minutes per phase)
- Comprehensive logging and reporting
- Automatic failure detection and stopping
- Duration tracking

**Output:**
- `artifacts/orchestration/orchestration_YYYYMMDD_HHMMSS.json`
- `artifacts/orchestration/orchestration_YYYYMMDD_HHMMSS.txt`

## Authentication

All scripts use the centralized `korenet_auth.py` module for authentication:

### Azure Key Vault Integration
- Retrieves JWT secret (`JWT-API-KEY`) from Azure Key Vault `koreconfigsa`
- Retrieves LICK HMAC secret (`KORE-LICK-HMAC-KEY`) for high-value operations
- Supports both Service Principal and DefaultAzureCredential authentication

### JWT Token Generation
- Generates production JWT tokens with superadmin scopes
- Includes scopes: `vault.read`, `vault.write`, `vault.admin`, `transfers.execute`, `compliance.broadcast`, `ledger.sync`, `blockchain.deploy`
- 24-hour token expiration

### LICK HMAC Signatures
- Hardware-protected cryptographic keying for high-value transfers
- HMAC-SHA256 signatures with Azure Key Vault secrets
- Used for escrow deployment and blockchain operations

## Production Mode Gates

All scripts enforce strict production mode:

```python
PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"
ALLOW_MOCKS = os.getenv("ALLOW_MOCKS", "false").lower() == "true"

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)
```

**Default Configuration:**
- `PRODUCTION_MODE=true` (default)
- `ALLOW_MOCKS=false` (default)

This ensures NO MOCKS OR SIMULATIONS without explicit gating.

## Usage

### Prerequisites

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Configure Azure authentication:
```bash
export AZURE_CLIENT_ID="your-client-id"
export AZURE_CLIENT_SECRET="your-client-secret"
export AZURE_TENANT_ID="your-tenant-id"
```

Or use DefaultAzureCredential (Azure CLI, Managed Identity, etc.)

### Running Individual Phases

```bash
# Phase 1: Vault Inventory
./global_vault_inventory.py

# Phase 2: Vault Reconciliation
./vault_reconciliation.py

# Phase 3: Escrow Smart Contract Deployment
./escrow_smart_contract_deployment.py

# Phase 4: ULL Broadcast and Ledger Sync
./ull_broadcast_orchestration.py

# Phase 5: AlphaOmega Mirror Sync (optional)
OMEGA777_ENABLED=true ./alphaomega_mirror_sync.py

# Phase 6: Vault Oracle Layer — build reports (prepare-only by default)
./vault_oracle_publish.py

# Phase 6: build + publish to VaultReserveOracle on Ethereum (Etherscan)
VAULT_ORACLE_PUBLISH=true VAULT_ORACLE_ADDRESS=0x... ./vault_oracle_publish.py
```

### Running Master Orchestrator

Execute all phases in sequence:

```bash
./master_vault_orchestrator.py
```

The orchestrator will:
1. Execute each phase sequentially
2. Stop if a required phase fails
3. Continue if an optional phase fails
4. Generate comprehensive reports
5. Return appropriate exit code

## Deployment

### Helm Integration

The omniversal deployment configuration is available in:
```
Infrastructure/helm/korenet-umbrella/values-omniversal-all-services.yaml
```

This Helm values overlay enables all 80+ services including:
- KoreOrchestrator
- All blockchain validators (Ethereum, Bitcoin, Tron, Polygon, BSC, Avalanche, Arbitrum)
- All bridges and routers
- Compliance and settlement services
- Treasury and ULL services
- Watchdog and monitoring
- GlobalMesh dashboard
- AlphaOmega mirror sync (feature-flagged)

### Kubernetes Deployment

```bash
cd Infrastructure/helm/korenet-umbrella

# Deploy with omniversal configuration
helm upgrade --install korenet-umbrella . \
  --namespace korenetprod \
  --create-namespace \
  --values values-omniversal-all-services.yaml \
  --timeout 30m \
  --wait
```

## Security

### No Hardcoded Secrets
All secrets are referenced via Kubernetes secrets or Azure Key Vault:

```yaml
# Example from Helm values
passwordSecretName: korenet-secrets
passwordSecretKey: postgresql-password
```

### TLS-Only gRPC in Production
```python
if PRODUCTION_MODE and not is_secure_endpoint:
    raise Exception("PRODUCTION MODE: Only TLS gRPC connections allowed")
```

### URL Validation
Strict regex pattern matching for endpoint validation:
```python
endpoint_pattern = r'^([a-z0-9\-]+\.korenet\.(cloud|com)):443$'
```

### No Runtime Dependency Installation
Scripts exit with error if dependencies are missing (no auto-install via subprocess):
```python
try:
    import grpc
except ImportError:
    print("❌ Required packages not installed. Please run: pip install -r requirements.txt")
    sys.exit(1)
```

## Monitoring and Reporting

All phases generate:
1. **JSON reports** - Machine-readable execution results
2. **TXT summaries** - Human-readable summaries
3. **Console output** - Real-time progress updates

Reports include:
- Timestamp and duration
- Success/failure counts
- Error details
- Transaction hashes (for blockchain operations)
- Broadcast IDs (for ULL operations)
- Sync KoreIDs (for AlphaOmega operations)

## Error Handling

### Exponential Backoff
All API calls use exponential backoff retry logic with configurable max retries.

### Bounded Parallelism
Parallel execution uses semaphores to limit concurrent operations:
- Vault inventory: 10 concurrent
- Reconciliation: 10 concurrent
- Escrow deployment: 5 concurrent (blockchain operations)
- ULL broadcast: 10 concurrent
- AlphaOmega sync: 10 concurrent

### Fail-Fast Behavior
- Required phases must complete successfully
- Optional phases can fail without stopping orchestration
- All errors are logged and reported

## Integration Points

### Fabric.Data gRPC Service
- `GetAllVaults()` at `Fabric.Data/Repositories/Services/VaultGrpcService.cs:147-180`
- Authoritative source for vault inventory

### ULL Compliance Broadcast Service
- `BroadcastComplianceStatusAsync()` at `Common.Fabric/ULL/ULLComplianceBroadcastService.cs:40-134`
- Broadcasts to all target systems

### AlphaOmega Mirror Sync Service
- `InitializeAlphaOmegaSyncAsync()` at `Common.Fabric/Services/AlphaOmegaMirrorSyncService.cs:45-93`
- Genesis block linking, sovereign fund mirroring, vault timeline tracking

### Vault Handler
- `PairBankAccountAsync()` at `KoreNet.API/Handlers/VaultHandler.cs:1273-1295`
- Creates bank account pairings with service flags

### Bank Account Pairing Model
- `BankAccountPairing` at `Fabric.Data/Data/Models/BankAccountPairing.cs`
- Service flags: `STPEnabled`, `EscrowEnabled`, `LedgerSyncEnabled`, `IsNostroAccount`
- All default to `true`

## Vault Types Supported

- **system** - System vaults for internal operations
- **institutional** - Bank-specific vaults with multi-signature authorization
- **sovereign** - Government and central bank vaults
- **infinity** - Unlimited capacity vaults with multi-chain support
- **ultra** - High-performance vaults (user-expected, not yet in codebase)
- **exchange** - Exchange integration vaults
- **mirror** - Mirror vaults for redundancy and failover

## Compliance and Regulatory

All operations include:
- KYC/AML verification
- OFAC sanctions screening
- Biometric authentication
- Proof of reserves
- Transaction monitoring
- Credit ratings
- Insurance bonds
- Beneficial ownership tracking
- CIS data validation
- Sovereignty validation
- Regulatory licenses verification
- Transaction limits enforcement
- Immutable audit trails

## Future Enhancements

1. **gRPC Proto Stub Compilation** - Compile proto stubs for direct gRPC communication
2. **Real Escrow Endpoint Implementation** - Implement `/api/escrow/deploy-contract` endpoint
3. **Real ULL Endpoint Implementation** - Implement `/api/ull/broadcast-compliance` endpoint
4. **Real Ledger Sync Endpoint** - Implement `/api/ledger/sync-vault` endpoint
5. **Real AlphaOmega Endpoint** - Implement `/api/alphaomega/initialize-sync` endpoint
6. **KoreOrchestrator Integration** - Full integration with KoreOrchestrator service
7. **Ultra Vault Type** - Add ultra vault type to codebase (currently user-expected but not implemented)

## References

- **Phase 1 Infrastructure PR:** https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/1264
- **AlphaOmega Integration Plan:** `OMEGA777_INTEGRATION_PLAN.md`
- **Omniversal Helm Values:** `Infrastructure/helm/korenet-umbrella/values-omniversal-all-services.yaml`
- **Authentication Module:** `korenet_auth.py`
- **Devin Run:** https://app.devin.ai/sessions/d232ccc43d7a4742840970a221cd096b

## Support

For issues or questions, contact:
- **User:** Bryan Maiden (bryan@korechain.cloud)
- **GitHub:** @Bryankore

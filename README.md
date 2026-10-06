
KoreNet Omega Ultra — Universal Payment Gateway & Settlement System v7.7.7

[![CI](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/workflows/ci.yml/badge.svg)](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-7.7.7-blue.svg)](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/releases/tag/7.7.7)
[![Tier](https://img.shields.io/badge/tier-Omega%20Ultra-gold.svg)](https://github.com/Kore-Collective-Pty-Ltd/KoreNet)

<!-- Repository access verified -->
<!-- Verification test: repo access, lint, and PR workflow confirmed -->
<!-- Devin verification: access, lint, and draft PR workflow confirmed -->
<!-- Omega Ultra - Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator -->

Overview
--------
KoreNet Omega Ultra v7.7.7 is a comprehensive military-sovereign omniversal universal payment gateway and settlement system featuring a 6-layer payment processing architecture with optional escrow smart contract (ESC) integration. The system supports both legacy transaction completion and modern ESC-protected processing with full passport integration, symbolic transaction processing, and KoreOrchestrator orchestration capabilities. Outputs supported: JSON, PDF, XLSX, CSV.

### Omega Ultra Features
- **Military Sovereign Mode**: Military-grade sovereign capabilities for secure financial operations
- **Omniversal Orchestration**: Cross-system omniversal workload orchestration
- **Universal Mode**: Universal mode across all systems and tiers
- **Passport Integration**: Global passport identity system integration
- **Symbolic Integration**: Symbolic transaction processing capabilities
- **KoreOrchestrator**: Advanced orchestration system for cross-module integration

Key files
---------
- `Scripts/generate_kip_reports.py` — main script exposing both a CLI and a programmatic API `generate_reports(output_dir, formats)`.
- `Scripts/_run_test_generate.py` — helper that exercises the programmatic API and prints created file information.
- `requirements.txt` — Python dependencies needed to run the script and tests.
- `tests/test_generate_kip_reports.py` — pytest tests that validate outputs (JSON, PDF, XLSX, CSV).
- `.github/workflows/ci.yml` — GitHub Actions workflow to run tests on push/PR.

CLI Usage
---------
Generate all formats into the default `kip_reports` directory:

```powershell
python .\Scripts\generate_kip_reports.py -o .\kip_reports -f pdf,xlsx,csv,json
```

Options:
- `--output-dir, -o`: Output directory for generated reports (defaults to `kip_reports` relative to repo).
- `--formats, -f`: Comma-separated list of formats to generate. Options: `pdf`, `xlsx`, `csv`, `json`.

Programmatic API
----------------
You can import and call the helper directly from Python:

```python
from scripts.generate_kip_reports import generate_reports

paths = generate_reports('path/to/outdir', formats=('pdf','xlsx','csv','json'))
print(paths)  # dict mapping format -> file path
```

Testing
-------
Install requirements and run pytest:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
```

The tests validate:
- JSON file is created and contains `kip_workflow_full_integration`.
- PDF contains the title text (extracted via `PyPDF2`).
- XLSX and CSV contain expected table headers and matching columns.

CI

### Security
- Double-layer encryption (AES-256)
- Multi-signature authentication (M-of-N)
- JWT token authentication
- Rate limiting and DDoS protection
- Comprehensive audit trails
- Merkle tree generation for transaction integrity

### PayLockX Integration
- Threading-aware vault operations
- Real-time balance consistency
- Multi-signature validation with threading
- Vault session locking/unlocking
- Cryptographic audit trail generation

### Mathematical Formulas
- Balance perpetuation: `B_t = B_{t-1} + Σ(T_in - T_out) * V_auth`
- Co-signer validation: `V_auth = 1 if Σ(S_j * K_j) >= M else 0`
- KorePulse polling: `F_p = max(F_min, ln(T_24h + 1)/α)`
- Stablecoin transition: `α(t) = 0.5 * (1 - e^(-t/180))`

## Payment Processing Architecture

KoreNet implements a 6-layer payment processing architecture that ensures secure, compliant, and auditable transaction handling for both domestic and cross-border settlements.

### Layer 0: Account Validation
```
[0-Value Test Transaction] ──► Confirm account exists/active
```

### Layer 1: Settlement Posting
**Domestic (SARB/Samos):**
```
Settlement Amount ──► Bank Settlement Account ──► Bank clears ──► Core Banking Ledger Update
```

**Cross-border USD (Uganda):**
```
Settlement Amount ──► Nostro / Corresponding Bank Account ──► Funds stay in USD ──► Local Account Credit Triggered ──► Core Banking Ledger Update
```

### Layer 2: Ledger Posting
```
[Common Ledger / Common Pool Account]
    └─ Post only *after settlement cleared*
    └─ Ledger now reflects *actual settled value*
    └─ MT910 / Remittance already confirmed
```

### Layer 3: Merge & Reconcile
```
[Ledger Merge with Account]
    └─ Only after settlement posted
    └─ Reconciliation confirms balance matches settled funds
    └─ Now the account correctly shows updated funds
```

### Layer 4: Payment Execution
```
[Payment Triggered]
    └─ Payment references ledger transaction
    └─ Funds flow to target account
    └─ Core banking updates payment status
```

### Layer 5: Product Integration
```
[KoreVault / KoreNet / Other Products]
    └─ Pull from reconciled ledger
    └─ Account balance now reflects *settled + paid funds*
    └─ Product systems fully synchronized
```

This layered approach ensures:
- **Compliance**: Each layer validates and confirms before proceeding
- **Auditability**: Complete transaction trail from validation to final integration
- **Reliability**: Settlement confirmation before ledger posting prevents inconsistencies
- **Scalability**: Products integrate from reconciled ledger state

### Escrow Smart Contract Integration

Each layer is protected by dedicated escrow smart contracts that ensure transaction completion or atomic rollback:

- **AccountValidationEscrow.sol**: Guarantees account validation with 0-value test transactions
- **SARBSettlementEscrow.sol / CrossBorderEscrow.sol**: Manages settlement funds until bank confirmation
- **LedgerPostingEscrow.sol**: Ensures atomic ledger updates with MT910 validation
- **ReconciliationEscrow.sol**: Validates balance consistency and prevents double-spending
- **PaymentExecutionEscrow.sol**: Guarantees payment delivery or automatic refund
- **ProductSyncEscrow.sol**: Coordinates multi-system updates across KoreNet ecosystem

#### Master Escrow Controller

The **MasterEscrowController.sol** orchestrates all layer escrows:
- Initializes complete escrow chain for each transaction
- Manages layer-by-layer progression
- Handles atomic rollback on any layer failure
- Provides immutable audit trail with Merkle tree verification

#### Escrow Functions

Each escrow contract implements standard functions:
- `lockFunds()`: Secure funds at layer entry
- `validateConditions()`: Verify layer-specific requirements
- `executeLayer()`: Process layer operations
- `confirmCompletion()`: Mark layer as completed
- `initiateRollback()`: Handle failure recovery

## Getting Started

### Prerequisites
- .NET 9.0 SDK
- Azure SQL Database (managed)
- Azure Cache for Redis (managed)
- Docker (optional)

### Building the Solution
```bash
dotnet restore
dotnet build
```

### Running with Docker (Compliance Optimized)
```bash
# Option 1: Quick deployment (images pre-built)
./start.sh

# Option 2: Full build and deploy
./start.sh --build

# Option 3: Manual separated build and deploy
cd Infrastructure/helm
./build-images.sh  # Parallel builds
./deploy-umbrella.sh  # Fast deployment
```

### Running with Docker Compose (Development)
```bash
cd Infrastructure
docker-compose up -d
```

### Running Individual Services (Development)
```bash
# API Gateway
cd KoreNet.API
dotnet run

# Data Layer
cd Fabric.Data
dotnet run
```

## API Documentation

### Vault Operations
- `GET /api/vault/{vaultId}/balance` - Get vault balance
- `POST /api/vault/{vaultId}/update` - Update vault balance
- `POST /api/vault/paylockx` - Create PayLockX vault
- `POST /api/vault/{vaultId}/validate-multisig` - Validate multi-signature

### Transfer Operations
- `POST /api/transfer/vault-to-vault` - Transfer between vaults
- `POST /api/transfer/crypto-transfer` - Transfer crypto to external address
- `POST /api/transfer/fiat-conversion` - Convert between fiat currencies
- `POST /api/transfer/lick-extraction` - Extract liquidity using LICK
- `GET /api/transfer/status/{transferId}` - Get transfer status

### Escrow Operations
- `POST /api/escrow/initialize` - Initialize escrow chain for transaction
- `GET /api/escrow/status/{transactionId}` - Get escrow chain status
- `POST /api/escrow/progress/{transactionId}` - Progress through escrow layers
- `POST /api/escrow/rollback/{transactionId}` - Initiate escrow rollback
- `GET /api/escrow/contracts/{transactionId}` - Get all escrow contracts for transaction

### Universal Payment Gateway
- `POST /api/gateway/process-payment` - Process payment through 6-layer architecture
- `GET /api/gateway/layer-status/{transactionId}` - Get layer-by-layer status
- `POST /api/gateway/reconcile` - Trigger comprehensive reconciliation
- `GET /api/gateway/audit-trail/{transactionId}` - Get complete audit trail

### Identity Operations
- `POST /api/identity/create` - Create user
- `GET /api/identity/{userId}` - Get user details

### Postman Collections

For comprehensive API testing and integration, we provide ready-to-use Postman collections in the `deliverables/` directory:

#### Bitcoin-Bank-Bridge Master Collection
Complete E2E bridge collection for bridging on-chain Bitcoin transactions with off-chain banking payments.

- **File**: [`deliverables/Bitcoin-Bank-Bridge-Master-Collection.postman_collection.json`](deliverables/Bitcoin-Bank-Bridge-Master-Collection.postman_collection.json)
- **Documentation**: [`deliverables/Bitcoin-Bank-Bridge-README.md`](deliverables/Bitcoin-Bank-Bridge-README.md)
- **Features**:
  - 🔍 Bridge Health & Monitoring
  - 🏁 Complete 5-step bridge workflow (TX Link, KYC, Payment Mirror, Validation, Audit)
  - ✅ Enhanced verification suite with TXID ↔ UETR mapping
  - 🔄 Webhook & async processing support
  - Pre-request automation (UUID, TXID, UETR generation)
  - Comprehensive test assertions for each endpoint

#### Other Collections
- **KoreNet Transfer Endpoints**: Crypto/fiat transfer operations including USDT, vault operations, and LICK liquidity extraction
- **KoreNet OpenBanking API**: Open banking integration endpoints
- **KoreNet DAO Approval System**: Decentralized governance and approval workflows

**Validation**: Run `python3 deliverables/validate-bitcoin-bridge-collection.py` to validate the Bitcoin-Bank-Bridge collection structure.

## Configuration

### Connection Strings
```json
{
  "ConnectionStrings": {
    "FabricDb": "Server=localhost;Database=KoreNetFabric;Trusted_Connection=true;"
  }
}
```

### JWT Configuration
```json
{
  "JWT": {
    "SecretKey": "your-secret-key",
    "Issuer": "korenet.cloud",
    "Audience": "korenet.api"
  }
}
```

### Encryption Configuration
```json
{
  "Encryption": {
    "Key": "base64-encoded-key"
  }
}
```

## PayLockX Integration

See [PayLockX-Integration-Specifications.md](PayLockX-Integration-Specifications.md) for detailed integration requirements and API specifications.

## Testing

### Unit Tests
```bash
dotnet test
```

### Integration Tests
```bash
dotnet test --filter Category=Integration
```

### Load Testing
```bash
# Use provided load testing scripts
./Scripts/load-test.sh
```

## Deployment

### Docker Deployment
```bash
docker-compose -f Infrastructure/docker-compose.yml up -d
```

### Kubernetes Deployment
```bash
kubectl apply -f Infrastructure/k8s/
```

## Monitoring

### Health Checks
- API Gateway: `https://api.korenet.cloud/health`
- Data Layer: `http://korenet-fabric-data:5001/health`
- Business Modules: Individual health endpoints

### Metrics
- Prometheus metrics available at `/metrics` endpoints
- Grafana dashboards in `Infrastructure/grafana/`

## Security Considerations

### Vault Security
- All vault operations require multi-signature validation
- Real-time balance consistency monitoring
- Automatic vault locking on suspicious activity
- Comprehensive audit logging

### Data Protection
- Double-layer encryption for sensitive data
- TLS 1.3 for all communications
- ECDSA signatures for transaction validation
- Merkle tree audit trails

## Contributing

1. Fork the repository
2. Create a feature branch
3. Implement changes with tests
4. Submit a pull request

## License

Copyright (c) 2024 KoreNet Enterprise. All rights reserved.
# Trigger container builds for version 2.0.5
<!-- Force settlement implementation complete - September 10, 2025 -->

## Suggestions (Implemented)

All previously listed enhancements have been implemented:

- PDF bookmarks: Added during ReportLab build and reinforced via PyPDF2 post-processing.
- CI badge/workflow: Badge above; workflow at `.github/workflows/ci.yml` runs tests, builds package, and smoke-tests Docker.
- Packaging: `pyproject.toml` and `setup.cfg` configured with console scripts.
- Docker image: `Dockerfile` builds a minimal image; default entrypoint generates reports to `/data`.
- Integration tests: Tests exercise CLI and verify artifacts; PDF bookmark presence is validated.

KoreNet Transaction Processor (utility)
--------------------------------------

This repo includes a lightweight transaction processing utility for demos and smoke tests: `korenet_transaction_processor.py`.

- Default run (uses built-in sample data, disables network delay):

```powershell
py -3 .\korenet_transaction_processor.py --no-sleep
```

- With custom inputs and a report output file:

```powershell
py -3 .\korenet_transaction_processor.py `
  --transactions .\samples\transactions.sample.json `
  --bank-accounts .\samples\bank_accounts.sample.json `
  --max-attempts 3 `
  --delay 0.25 `
  --report-output .\settlement_report.json
```

Outputs include a real-time aggregate settlement report in the console and (optionally) a JSON file.

You can also use the installed console script after packaging/install:

```powershell
kip-generate --output-dir .\kip_reports --formats pdf,xlsx,csv,json
korenet-process --no-sleep --db-url "sqlite:///./.korenet.db" --report-output .\settlement_report.json
```

Database and real docs
----------------------

The processor can persist transactions and ledger entries to a database using SQLAlchemy. Defaults to a local SQLite file `.korenet.db`. You can point at Postgres, MySQL/MariaDB, or SQL Server by supplying a SQLAlchemy URL.

- Use SQLite (default):

```powershell
py -3 .\korenet_transaction_processor.py --no-sleep --db-url "sqlite:///./.korenet.db"
```

- Use Postgres:

```powershell
py -3 .\korenet_transaction_processor.py --db-url "postgresql+psycopg://user:pass@host:5432/korenet"
```

- Use MySQL/MariaDB:

```powershell
py -3 .\korenet_transaction_processor.py --db-url "mysql+mysqldb://user:pass@host:3306/korenet"
```

- Use SQL Server (ODBC):

```powershell
py -3 .\korenet_transaction_processor.py --db-url "mssql+pyodbc://user:pass@YourDSN?driver=ODBC+Driver+18+for+SQL+Server"
```

Use real transaction documents directly (extraction supports known formats such as `korenet_all_approved_vault_transfers_documentation.json`, 4ONE7 ledger mirror JSON, and escrow settlement summaries):

```powershell
py -3 .\korenet_transaction_processor.py `
  --use-real-docs .\korenet_all_approved_vault_transfers_documentation.json `
                 .\4one7_movement_ledger_mirror_1754651172.json `
                 .\7_7m_usd_flash_settlement_escrow_summary_20250912_073225.json `
  --db-url "sqlite:///./.korenet.db" `
  --no-sleep
```

Advanced options
----------------

- Structured JSON logs: set `KORENET_LOG_JSON=1` in the environment
- Dry-run (skip bank submission, simulate ACKs): `--dry-run`
- Control attempts and delay: `--max-attempts`, `--delay`/`--no-sleep`

Docker
------

Build and run the generator in a container (outputs mounted to a host folder):

```powershell
# Build
docker build -t kip-reports:local .

# Run (writes to .\kip_reports)
docker run --rm -v ${PWD}\kip_reports:/data kip-reports:local --output-dir /data --formats pdf,xlsx,csv,json
```
# Trigger deployment for PACS.008

# Koredoctor

Production-grade Kubernetes diagnosis and self-healing utility for AKS clusters.

## Quickstart

```
koredoctor scan --context akskoreneet
koredoctor repair --context akskoreneet --apply --force-prod --confirm I_UNDERSTAND_KOREDOCTOR_WILL_MUTATE_AKSKORENEET
```

## Examples for scoped namespaces

```
koredoctor scan --namespace kore-api --namespace kore-fabric
koredoctor scan --namespace-include 'kore-.*' --namespace-exclude 'kore-dev-.*'
```

## DRY RUN vs APPLY
- By default, koredoctor runs in DRY RUN mode (no mutations).
- To perform repairs, use `--apply` with all required prod guardrails.

## Flags
- `--allow-image-mutation` — allow changing image tags
- `--allow-config-copy` — allow copying ConfigMaps/Secrets
- `--allow-probe-tuning` — allow patching probe configs
- `--allow-resource-tuning` — allow patching resource requests/limits
- `--allow-scheduling-mutation` — allow patching tolerations/affinity
- `--allow-node-actions` — allow node cordon/uncordon

See the full documentation for more details.

---

## Settlement Infrastructure (net10.0)

New multi-rail settlement services added under `src/`.

### Service Map

| Service | Port | Purpose |
|---|---|---|
| `Liquidity.Oracle` | 5010 | Real-time liquidity snapshot (EVM, Nostro, Bridge, L2) |
| `Liquidity.Reservations` | 5011 | Atomic Redis holds with idempotency by TxId |
| `Settlement.RoutePlanner` | 5012 | Deterministic SHA-256 route selection with policy chain |
| `Settlement.StateMachine` | 5013 | Created→Routed→Reserved→Executing→AwaitingFinality→Settled |
| `Reconciliation.Engine` | 5014 | Ledger ingestion, matching, exception queue, sweep worker |
| `Explorer.ApiGateway` | 5015 | Etherscan-compatible public explorer API (YARP) |
| `Common.Eventing` | — | Shared: EventEnvelope, ErrorEvent, ServiceBus publisher, Teams alerts |

### Quick Start (local)

```powershell
# 1. Start infrastructure
cd infra ; docker compose up -d

# 2. Set required env
$env:SERVICEBUS_CONNECTION_STRING = "Endpoint=sb://..."

# 3. Run services (each in separate terminal)
dotnet run --project src/Liquidity.Oracle
dotnet run --project src/Liquidity.Reservations
dotnet run --project src/Settlement.RoutePlanner
dotnet run --project src/Settlement.StateMachine
dotnet run --project src/Reconciliation.Engine
dotnet run --project src/Explorer.ApiGateway
```

### Run Tests

```powershell
dotnet test src/Settlement.RoutePlanner.Tests   # deterministic routing + policy tests
dotnet test src/Liquidity.Reservations.Tests    # idempotency + TTL (needs Docker)
dotnet test src/Common.Eventing.Tests           # no-silent-errors, error codes
```

### Key curl Examples

**Plan a route:**
```bash
curl -X POST http://localhost:5012/route -H "Content-Type: application/json" \
  -d '{"amount":10000,"asset":"USD","sourceNet":"NOSTRO","destNet":"EVM","riskTier":"STANDARD","deadlineUtc":"2099-01-01T00:00:00Z","settlementType":"FIAT_TO_CRYPTO","clientId":"c1","correlationId":"corr-1"}'
```

**Reserve liquidity (idempotent by txId):**
```bash
curl -X POST http://localhost:5011/reserve -H "Content-Type: application/json" \
  -d '{"asset":"USD","net":"NOSTRO","amount":10000,"ttlSeconds":300,"txId":"tx-001","correlationId":"corr-1"}'
```

**Create settlement + transition:**
```bash
ID=$(curl -sX POST http://localhost:5013/settlements -H "Content-Type: application/json" \
  -d '{"txIntentId":"i-1","routeDecisionId":"abc123def456789a","correlationId":"corr-1"}' | jq -r .id)
curl -X POST http://localhost:5013/settlements/$ID/transition \
  -H "Content-Type: application/json" -d '{"targetState":"Routed","reason":"route selected"}'
```

**Ingest ledger entry:**
```bash
curl -X POST http://localhost:5014/entries -H "Content-Type: application/json" \
  -d '{"type":"BankStatement","asset":"USD","net":"NOSTRO","amount":10000,"settlementId":"SET-abc","correlationId":"corr-1","entryTimestamp":"2025-01-01T12:00:00Z"}'
```

**Explorer (Etherscan-compatible):**
```bash
curl "http://localhost:5015/api?module=account&action=txlist&address=0x123&apikey=dev-api-key"
```

### App Insights KQL

```kql
// Settlement failures by error code
customEvents
| where name == "settlement.state.changed"
| where tostring(customDimensions.To) == "Failed"
| summarize count() by tostring(customDimensions.FailureCode)
| order by count_ desc

// Reconciliation exceptions (hourly)
customEvents | where name startswith "reconciliation."
| summarize count() by bin(timestamp, 1h) | render timechart

// Route planning P95 latency
requests | where name == "POST /route"
| summarize percentile(duration, 95) by bin(timestamp, 5m) | render timechart
```

### Azure Infra

```powershell
az deployment group create \
  --resource-group korenet-rg \
  --template-file infra/bicep/main.bicep \
  --parameters environmentName=prod serviceBusSku=Premium
```

Provisions: Service Bus namespace + 5 error topics, App Insights + Log Analytics, Key Vault, Redis Cache, User-Assigned Managed Identity with Service Bus Sender + Receiver roles.

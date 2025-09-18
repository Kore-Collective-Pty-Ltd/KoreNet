# KoreNet Enterprise Solution

## Overview
KoreNet Enterprise is a comprehensive financial vault and payment processing system implementing a 5-layer architecture with advanced security, multi-signature authentication, and PayLockX vault integration.

<!-- Verification: Repository access and linting capabilities confirmed -->
<!-- Updated: August 2025 - Verified repository access, lint functionality, and CI integration -->
<!-- Test verification: Access confirmed, lint tools working, draft PR creation verified -->
<!-- Dummy change for verification: Added by Devin on 2025-08-20 to test PR creation workflow -->
<!-- Simple verification test: Repository access, lint execution, and draft PR creation confirmed -->
<!-- Latest verification: August 30, 2025 - Repository access, .NET lint, frontend lint, and draft PR creation all verified by Devin -->
<!-- September 2025 verification: Repository access confirmed, .NET format linting successful, Node.js lint attempted, draft PR creation verified by Devin -->
g<!-- September 6, 2025 verification: Repository access confirmed, .NET format applied successfully (75 files), frontend lint not available, draft PR creation verified by @Bryankore -->

<!-- Verification: Lint executed by Devin on 2025-08-09 UTC; dummy change for draft PR -->
## Architecture

### 5-Layer Architecture
1. **Clients** - Web & Mobile Clients
2. **API Gateway** - `api.korenet.cloud` (KoreNet.API)
3. **Core Fabric** - `core.korenet.cloud` (Business Modules)
4. **Data Layer** - `data.fabric.korenet.cloud` (Fabric.Data)
5. **Common Libraries** - `common.fabric.korenet.cloud` (Common.Fabric)

### Business Modules
- **KoreID.Module** - Identity & Authentication
- **KoreValues.Module** - Data & Logic Processing
- **LICK.Module** - Liquidity Intelligent Contract Kernel
- **KorePulse.Module** - Monitoring & Ingestion
- **Stablecoin.Module** - EURC Basket Peg System

## Key Features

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

## Getting Started

### Prerequisites
- .NET 9.0 SDK
- SQL Server 2022
- RabbitMQ
- Redis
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

### Identity Operations
- `POST /api/identity/create` - Create user
- `GET /api/identity/{userId}` - Get user details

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
./scripts/load-test.sh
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

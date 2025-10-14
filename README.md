KoreNet — KIP Workflow Report Generator

[![CI](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/workflows/ci.yml/badge.svg)](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/workflows/ci.yml)

Overview
--------
This repository contains a small Python utility to generate KIP workflow documentation reports from an in-memory JSON payload. Outputs supported: JSON, PDF, XLSX, CSV.

Key files
---------
- `scripts/generate_kip_reports.py` — main script exposing both a CLI and a programmatic API `generate_reports(output_dir, formats)`.
- `scripts/_run_test_generate.py` — helper that exercises the programmatic API and prints created file information.
- `requirements.txt` — Python dependencies needed to run the script and tests.
- `tests/test_generate_kip_reports.py` — pytest tests that validate outputs (JSON, PDF, XLSX, CSV).
- `.github/workflows/ci.yml` — GitHub Actions workflow to run tests on push/PR.

CLI Usage
---------
Generate all formats into the default `kip_reports` directory:

```powershell
python .\scripts\generate_kip_reports.py -o .\kip_reports -f pdf,xlsx,csv,json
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

## Suggestions

Short, actionable recommendations to improve this project further:

- **Inject PDF bookmarks**: Post-process the generated PDF with `PyPDF2` or `pikepdf` to insert outline/bookmark entries so readers can navigate sections directly.
- **Add CI badge**: After you push the CI workflow to GitHub, add the Actions badge near the top of this README pointing to the workflow run.
- **Package and release**: Add `setup.cfg`/`pyproject` packaging and publish a pip package or GitHub release for reproducible installs.
- **Docker image**: Provide a small `Dockerfile` to run the generator in CI or as a reproducible container (useful for scheduled report runs).
- **Add integration tests**: Add a smoke test that runs the generator and validates output artifacts in a container environment.
- **Add PDF bookmarks tests**: If PDF bookmarking is added, add tests that verify outline entries exist using `PyPDF2`.

If you want, I can implement any of the above: say which one and I'll add it and the necessary tests/workflow updates.

---
*Repository access verified - Devin*

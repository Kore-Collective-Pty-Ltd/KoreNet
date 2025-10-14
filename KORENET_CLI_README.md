# KoreNet CLI - All-in-One Credit & Compliance Restoration

## Overview

The KoreNet CLI (`korenet-cli.py`) is a production-ready command-line tool for managing KoreNet operations including credit issuance, compliance verification, blockchain transfers, ledger synchronization, and system deployment.

## Features

- **Balance Checking**: Query vault and account balances
- **Credit Issuance**: Emergency credit deployment for system continuity
- **Compliance Verification**: AML/KYC and regulatory compliance checks (SARB, OFAC, FATF)
- **Transaction Processing**: Cryptocurrency and fiat transfers with LICK authentication
- **Ledger Synchronization**: Universal Ledger Layer (ULL) broadcasting
- **Production Deployment**: Multi-domain production environment setup
- **Operations Management**: Alert and notification channel configuration
- **System Verification**: Comprehensive health checks across all services

## Installation

### Prerequisites

- Python 3.7 or higher
- Required Python packages:
  ```bash
  pip install requests pyjwt
  ```

### Setup

1. Clone the KoreNet repository
2. Navigate to the repository root:
   ```bash
   cd ~/repos/KoreNet
   ```

3. Make the CLI executable:
   ```bash
   chmod +x korenet-cli.py korenet-credit-restore.sh
   ```

## Configuration

The CLI uses environment variables for configuration:

### Required Variables

```bash
# KoreNet API Configuration
export KORENET_API_URL="https://api.korenet.cloud/api/v1"

# JWT Authentication (uses production secret by default)
export KORENET_JWT_SECRET="KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

# LICK Authentication (optional, for enhanced security)
export KORE_LICK_HMAC_KEY="your-lick-secret-key"

# Admin Email
export KORENET_SUPERADMIN_EMAIL="bryan@korechain.cloud"
```

### Optional Variables for Development

```bash
# For local development
export KORENET_API_URL="http://localhost:8081/api/v1"
export ENVIRONMENT="development"
```

## Usage

### Full Workflow (Recommended)

Run the complete credit & compliance restoration workflow:

```bash
# Using the wrapper script
./korenet-credit-restore.sh

# Or directly with Python
./korenet-cli.py workflow --threshold 1000 --invoice FZX05TJI-0275 --credit-amount 5000
```

### Individual Commands

#### 1. Check Balance

```bash
# Check default vault balance
./korenet-cli.py balance

# Check specific vault balance
./korenet-cli.py balance --vault-id VAULT-12345
```

#### 2. Issue Credit

```bash
./korenet-cli.py credit issue \
  --invoice FZX05TJI-0275 \
  --amount 5000 \
  --reason "Deployment Continuity Credit"
```

#### 3. Run Compliance Checks

```bash
# Strict mode (default)
./korenet-cli.py compliance verify --mode strict

# Standard mode
./korenet-cli.py compliance verify --mode standard
```

#### 4. Send Transactions

```bash
# Cryptocurrency transfer
./korenet-cli.py tx send \
  --asset ETH \
  --amount 30 \
  --to "binance:verified" \
  --purpose "Emergency Credit" \
  --autoapprove

# Fiat transfer
./korenet-cli.py tx send \
  --asset USD \
  --amount 10000 \
  --to "ACCOUNT-12345" \
  --purpose "Settlement Payment"
```

#### 5. Sync Ledger

```bash
# Sync all systems
./korenet-cli.py ledger sync --scope all --audit korevault

# Sync specific systems
./korenet-cli.py ledger sync --scope regional --audit koreguard
```

#### 6. Deploy Production

```bash
./korenet-cli.py deploy production \
  --domains "korechain.cloud,korenet.cloud"
```

#### 7. Update Operations

```bash
./korenet-cli.py ops update \
  --channels "Teams,Slack" \
  --escalation 30m
```

#### 8. Verify Systems

```bash
# Daily verification report
./korenet-cli.py verify all --report daily

# Weekly report
./korenet-cli.py verify all --report weekly
```

## Workflow Execution

The full workflow executes the following steps in sequence:

1. **Balance Check**: Verifies current vault/account balance
2. **Credit Issuance**: Issues emergency credit if balance is below threshold
3. **Compliance Verification**: Runs AML/KYC and regulatory checks
4. **Emergency Transfer**: Executes cryptocurrency transfer to exchange
5. **Ledger Sync**: Synchronizes with Universal Ledger Layer (ULL)
6. **Production Deployment**: Deploys services to production domains
7. **Operations Update**: Configures notification channels and alerts
8. **Final Verification**: Comprehensive system health check

## Authentication

The CLI supports multiple authentication methods:

### 1. JWT Authentication (Default)

- Automatically generates superadmin JWT tokens
- Valid for 72 hours
- Includes roles: `korevault.write`, `transfers.read`, `transfers.write`, `blockchain:production`

### 2. LICK Authentication (Enhanced)

- HMAC-SHA256 signature-based authentication
- Requires `KORE_LICK_HMAC_KEY` environment variable
- Adds additional security layer for sensitive operations

### 3. Combined Authentication

For maximum security, the CLI uses both JWT and LICK authentication when the LICK secret is provided.

## API Endpoints

The CLI integrates with the following KoreNet API endpoints:

- `GET /vault/{id}/balance` - Balance queries
- `POST /credit/issue` - Credit issuance
- `POST /compliance/verify` - Compliance verification
- `POST /blockchain/transfer` - Cryptocurrency transfers
- `POST /transfer/execute` - Fiat transfers
- `POST /ledger/sync` - Ledger synchronization
- `POST /deploy/production` - Production deployment
- `POST /ops/update` - Operations configuration
- `POST /verify/all` - System verification

## Logging

Logs are written to both console and file:

- **Log File**: `korenet_cli.log` (in current directory)
- **Format**: Timestamp - Level - Message
- **Levels**: INFO, WARNING, ERROR

Example log output:
```
2025-10-13 10:30:15 - INFO - ✅ JWT token generated successfully
2025-10-13 10:30:16 - INFO - [1/7] Checking current balance...
2025-10-13 10:30:17 - INFO - ✅ Current balance: 5000
2025-10-13 10:30:18 - INFO - [2/7] Running AML/KYC and Compliance checks...
```

## Error Handling

The CLI includes comprehensive error handling:

- **API Failures**: Retries with exponential backoff (future enhancement)
- **Authentication Errors**: Clear error messages with resolution steps
- **Network Issues**: Timeout handling (30 seconds default)
- **Invalid Parameters**: Argparse validation with helpful messages

## Production Mode

All operations execute in **PRODUCTION** mode by default:

- `blockchain_mode: "PRODUCTION"` - Real blockchain transactions
- No simulation or mock transactions
- All bridges, oracles, and validators enabled
- Full compliance and audit trail logging

## Security Considerations

1. **Never commit secrets**: Keep `KORE_LICK_HMAC_KEY` and custom JWT secrets secure
2. **Use environment variables**: Never hardcode credentials in scripts
3. **Rotate tokens**: JWT tokens expire after 72 hours
4. **Audit logs**: Review `korenet_cli.log` regularly
5. **Production access**: Restrict to authorized users only

## Troubleshooting

### Authentication Failures

```bash
# Verify environment variables
echo $KORENET_JWT_SECRET
echo $KORE_LICK_HMAC_KEY

# Test JWT generation
python3 -c "from korenet_cli import KoreNetCLI; cli = KoreNetCLI(); print('JWT OK')"
```

### API Connectivity Issues

```bash
# Test API endpoint
curl -I https://api.korenet.cloud/health

# Check network connectivity
ping api.korenet.cloud
```

### Balance Check Fails

```bash
# Use verbose mode (future enhancement)
./korenet-cli.py balance --vault-id VAULT-ID --verbose

# Check specific vault
./korenet-cli.py balance --vault-id MASTER-VAULT-001
```

## Development

### Running in Development Mode

```bash
export ENVIRONMENT="development"
export KORENET_API_URL="http://localhost:8081/api/v1"
./korenet-cli.py workflow
```

### Testing Individual Functions

```python
from korenet_cli import KoreNetCLI

cli = KoreNetCLI()
balance = cli.balance()
print(f"Balance: {balance}")
```

## Integration with Existing Scripts

The CLI can be used as a module in existing Python scripts:

```python
#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/ubuntu/repos/KoreNet')
from korenet_cli import KoreNetCLI

# Initialize CLI
cli = KoreNetCLI()

# Execute operations
balance = cli.balance()
if balance < 1000:
    cli.credit_issue("INV-001", 5000, "Low balance")
    
cli.compliance_verify(mode="strict")
cli.ledger_sync(scope="all", audit="korevault")
```

## Future Enhancements

- [ ] Retry logic with exponential backoff
- [ ] Verbose mode for debugging
- [ ] Batch operations support
- [ ] Configuration file support (YAML/JSON)
- [ ] Interactive mode with prompts
- [ ] Status dashboard display
- [ ] Webhook notifications
- [ ] Multi-tenant support

## Support

For issues, questions, or feature requests:

- **Documentation**: https://docs.devin.ai
- **Email**: bryan@korechain.cloud
- **Logs**: Check `korenet_cli.log` for detailed error messages

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.

## Version

- **Version**: 7.7.7
- **Last Updated**: 2025-10-13
- **Author**: Bryan Maiden (bryan@korechain.cloud)
- **Status**: Production Ready

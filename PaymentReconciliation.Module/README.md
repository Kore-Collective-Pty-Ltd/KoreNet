# Universal Payment Reconciliation System

KoreNet microservice for processing settlements from 14 banks using the Universal Settlement API pattern.

## Overview

This system provides reconciliation capabilities for both South African and international banks using a single PACS webhook endpoint following the ISO 20022 PACS.008 standard.

### Supported Banks

**South African Banks:**
- FNB (First National Bank) - FIRNZAJJ
- Standard Bank - SBZAZAJJ
- Capitec Bank - CABLZAJJ
- ABSA Bank - ABSAZAJJ
- Nedbank - NEDSZAJJ
- Discovery Bank - DISCZA22

**International Banks:**
- Barclays Bank Suisse SA - BARCCHZZ
- Barclays Bank PLC - BARCGB22
- Emirates NBD Bank - EBILAEAD
- HSBC Hong Kong - HSBCHKHHHKH
- JP Morgan Chase Bank - CHASUS33
- Wells Fargo Bank - WFBIUS6S
- Bank of America - BOFAUS3N
- Citibank N.A. - CITIUS33

## Architecture

### Universal Settlement API Pattern

All banks use the same PACS webhook endpoint at `/api/pacs/webhook` with ISO 20022 PACS.008 format. Banks are identified by their SWIFT codes in the beneficiary section of the settlement message.

### Components

1. **PACS Webhook Processor**: Receives settlements from universal endpoint
2. **Reconciliation Engine**: Matches settlements to expected ledger entries
3. **Balance Manager**: Tracks multi-provider account balances
4. **Admin Interface**: Manual reconciliation and monitoring

### Database Schema

- `payment_balances`: Multi-provider balance tracking
- `payment_ledger_entries`: Expected payment entries
- `payment_settlements`: Actual settlements from banks
- `reconciliation_logs`: Audit trail

## API Endpoints

### Webhook Endpoints

- `POST /webhook/pacs` - Universal PACS webhook for all banks
- `GET /webhook/health` - Webhook health check

### Admin Endpoints

- `POST /admin/reconcile?provider={bank}` - Manual reconciliation (provider optional)
- `GET /admin/unmatched?provider={bank}` - View unmatched settlements
- `GET /admin/stats` - Reconciliation statistics
- `GET /admin/logs?limit={n}&provider={bank}` - View reconciliation logs
- `GET /admin/health` - Admin health check

### Root Endpoints

- `GET /` - Service information
- `GET /health` - Service health check

## Setup

### Environment Variables

```bash
DATABASE_URL=postgresql://korenet:password@postgresql:5432/korenet
JWT_SECRET=your-jwt-secret
PORT=5000
DEBUG=False
```

### Installation

```bash
cd PaymentReconciliation.Module
pip install -r requirements.txt
```

### Database Initialization

```bash
python -c "from src.models import init_db; init_db()"
```

### Generate Superadmin Token

```bash
python scripts/generate_universal_settlement_token.py
```

This generates a JWT token with universal settlement permissions for all 14 banks.

## Usage

### Running the Service

```bash
# Development
python src/app.py

# Production
gunicorn --bind 0.0.0.0:5000 --workers 4 src.app:app
```

### Docker

```bash
docker build -t korenet-payment-reconciliation .
docker run -p 5000:5000 \
  -e DATABASE_URL=postgresql://... \
  -e JWT_SECRET=... \
  korenet-payment-reconciliation
```

### Scheduled Reconciliation

Run periodic reconciliation for all providers:

```bash
python scripts/scheduled_reconciliation.py
```

Or via cron:

```bash
*/15 * * * * cd /app && python scripts/scheduled_reconciliation.py >> logs/cron.log 2>&1
```

## Reconciliation Logic

### Matching Algorithm

1. **Exact Match**: Settlement amount equals remaining ledger amount → Mark SETTLED
2. **Partial Payment**: Settlement < remaining → Mark PARTIAL
3. **Overpayment**: Settlement > remaining → Mark SETTLED with warning

### Settlement Processing Flow

1. Webhook receives PACS.008 settlement
2. Extract SWIFT code from beneficiary
3. Identify bank provider from configuration
4. Create settlement record
5. Attempt immediate reconciliation
6. Update balances

## Testing

```bash
# Run all tests
pytest tests/ -v

# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v

# With coverage
pytest tests/ --cov=src --cov-report=html
```

## Deployment

### Kubernetes/Helm

The service is deployed via Helm chart in `Infrastructure/helm/korenet-umbrella/charts/settlement/`.

```bash
helm upgrade --install settlement ./Infrastructure/helm/korenet-umbrella/charts/settlement \
  --set database.url=$DATABASE_URL \
  --set jwt.secret=$JWT_SECRET
```

### Monitoring

- Check `/health` endpoint for service status
- View `/admin/stats` for reconciliation statistics
- Monitor `/admin/logs` for reconciliation activity
- Query `/admin/unmatched` for pending items

## Integration with KoreNet

### PACS Webhook

This service processes settlements received at the KoreNet PACS webhook endpoint (`/api/pacs/webhook`). All banks send settlements using the same ISO 20022 PACS.008 format.

### Universal Settlement Pattern

Following the pattern from `universal_settlement_gowthega_galaxy.json`:

```json
{
  "transaction_id": "TX-123",
  "amount": 1000000.00,
  "currency": "USD",
  "beneficiary": {
    "swift_code": "CHASUS33",
    "account_number": "123456789"
  },
  "pacs008": {
    "Document": { ... }
  }
}
```

### Authentication

Use the generated superadmin JWT token for authentication:

```bash
curl -H "Authorization: Bearer $UNIVERSAL_SETTLEMENT_TOKEN" \
     https://api.korenet.cloud/admin/stats
```

## Development

### Code Formatting

```bash
black src/ tests/
isort src/ tests/
```

### Linting

```bash
flake8 src/ tests/
```

## Security

- JWT authentication via KoreNet infrastructure
- Database credentials via environment variables
- HTTPS for webhook endpoints
- HMAC validation for PACS webhooks (inherited from KoreNet)

## Support

For issues or questions, contact the KoreNet team at bryan@korenet.cloud.

## License

Proprietary - Kore Collective Pty Ltd

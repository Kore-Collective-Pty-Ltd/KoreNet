# Bitcoin Service Module

Comprehensive Bitcoin Service API for KoreNet infrastructure providing Bitcoin transfers, compliance checking, and cross-border bridge services.

## Features

- **Bitcoin Transfers**: Hybrid approach using full Bitcoin node with external API fallbacks
- **Compliance Engine**: AML/sanctions checking with Chainalysis and Elliptic integration
- **Cross-Border Bridges**: BTC↔ETH, BTC↔Gold, BTC↔Fiat swaps
- **Production Ready**: Docker containerization, Kubernetes deployment, monitoring

## API Endpoints

### Bitcoin Operations
- `GET /btc/node/status` - Bitcoin node status
- `POST /btc/send` - Send Bitcoin transaction
- `GET /btc/transaction/:txid/status` - Transaction status
- `GET /btc/fees` - Current fee estimates
- `GET /btc/balance/:address` - Address balance

### Compliance
- `POST /compliance/aml-check` - AML compliance check
- `GET /compliance/sanctions/:address` - Sanctions screening
- `GET /compliance/risk-score/:address` - Risk assessment

### Bridge Services
- `GET /bridge/supported-pairs` - Supported swap pairs
- `GET /bridge/exchange-rate/:from/:to` - Exchange rates
- `POST /bridge/estimate` - Swap estimation
- `POST /bridge/swap` - Execute swap
- `GET /bridge/swap/:swapId/status` - Swap status

## Environment Variables

```bash
NODE_ENV=production
PORT=8080
BITCOIN_NODE_HOST=bitcoin-node
BITCOIN_NODE_PORT=8332
BITCOIN_RPC_USER=bitcoin
BITCOIN_RPC_PASSWORD=<redacted:rotate>
DATABASE_URL=postgresql://postgres:password@postgresql:5432/korenet
JWT_SECRET=your-jwt-secret
CHAINALYSIS_API_KEY=your-chainalysis-key
ELLIPTIC_API_KEY=your-elliptic-key
BITGO_ACCESS_TOKEN=your-bitgo-token
```

## Deployment

### Docker
```bash
docker build -t bitcoin-service .
docker run -p 8080:8080 bitcoin-service
```

### Kubernetes
```bash
helm install bitcoin-service ./charts/bitcoin-service
```

## Security

- JWT authentication required for all endpoints
- Rate limiting (100 requests per 15 minutes)
- CORS protection
- Helmet security headers
- Input validation with Joi schemas
- Network policies for pod-to-pod communication

## Monitoring

- Prometheus metrics exposed
- Health check endpoint at `/health`
- Structured logging with Winston
- Request/response tracking

# KoreNet Edge Nodes - South African Banks

Local compliance and transaction relay servers deployed at each South African bank.

## Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                    KoreNet Central Cluster                      │
│                    (api.korenet.cloud)                          │
└──────────┬─────────┬─────────┬──────────┬──────────┬──────────┘
           │         │         │          │          │
     WireGuard  WireGuard WireGuard WireGuard  WireGuard
     Tunnel     Tunnel    Tunnel    Tunnel     Tunnel
           │         │         │          │          │
┌──────────┴──┐ ┌────┴─────┐ ┌┴────────┐ ┌┴───────┐ ┌┴─────────┐
│  ABSA Edge  │ │FNB Edge  │ │Nedbank  │ │Capitec │ │Std Bank  │ ...
│  Node       │ │Node      │ │Edge Node│ │Edge    │ │Edge Node │
│             │ │          │ │         │ │Node    │ │          │
│ • Compliance│ │• Compli. │ │• Compli.│ │• Comp. │ │• Compli. │
│ • SARB      │ │• SARB    │ │• SARB   │ │• SARB  │ │• SARB    │
│ • POPIA     │ │• POPIA   │ │• POPIA  │ │• POPIA │ │• POPIA   │
│ • ISO 20022 │ │• ISO2002 │ │• ISO200 │ │• ISO20 │ │• ISO2002 │
│ • Tx Relay  │ │• Tx Relay│ │• TxRly  │ │• TxRly │ │• Tx Relay│
│ • SQL Ledger│ │• SQL Led.│ │• SQL Ld.│ │• SQL L.│ │• SQL Led.│
└─────────────┘ └──────────┘ └─────────┘ └────────┘ └──────────┘
```

## Banks

| Bank | Code | SWIFT BIC | Tier | Connectivity |
|------|------|-----------|------|-------------|
| ABSA Bank | ABSA | ABSAZAJJ | Premium | ExpressRoute |
| First National Bank | FNB | FIABORJ1 | Premium | ExpressRoute |
| Nedbank | NED | NEDSZAJJ | Premium | ExpressRoute |
| Capitec Bank | CAP | CABORJ1 | Standard | VPN |
| Standard Bank | STD | SBZAZAJJ | Premium | ExpressRoute |
| Investec Bank | INV | LOYDGB21 | Premium | ExpressRoute |

## Edge Node Capabilities

- **Compliance Engine**: Real-time SARB + POPIA validation
- **Transaction Relay**: ISO 20022 / SWIFT MT103 relay with rate limiting
- **Data Sovereignty**: Cross-border data flow blocking (POPIA compliant)
- **Immutable Ledger**: SQL Database with ledger enabled for audit trail
- **Encrypted Tunnel**: WireGuard + quantum-resistant layer to central cluster
- **Health Monitoring**: Prometheus metrics + heartbeat to central cluster
- **Jurisdiction Routing**: Payments enter/exit through same-jurisdiction nodes
- **Payment Rails**: SAMOS, SIRESS, EFT_ZA, RTC_ZA, SWIFT_GPI tied to ZA nodes

## Deployment

### Prerequisites
- Azure CLI authenticated
- Helm 3.x
- kubectl configured

### Deploy all banks
```bash
./deploy-all-banks.sh production all
```

### Deploy single bank
```bash
./deploy-all-banks.sh production absa
```

### Terraform infrastructure
```bash
cd terraform
terraform init
terraform plan
terraform apply
```

## Configuration

Per-bank configurations are in `configs/`:
- `configs/absa.yaml`
- `configs/fnb.yaml`
- `configs/nedbank.yaml`
- `configs/capitec.yaml`
- `configs/standard_bank.yaml`
- `configs/investec.yaml`

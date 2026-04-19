# KoreBridge — Cross-Chain and Bitcoin–Fiat Bridge

**Module:** `KoreBridge.Module/` (with `BridgeDeployment.Module/`, `ChainDeployment.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreBridge is the cross-chain and crypto-fiat bridge of KoreNet. It owns
the movement of value between public chains (BTC, ETH, TRON, Polygon,
BSC, Avalanche, Arbitrum) and between those chains and KoreNet's fiat
rails. Its responsibilities include the Bitcoin↔Fiat bridge relay,
cross-chain orchestration (swaps, wraps, burns, mints) and blockchain
anchoring of bridge events for audit via KoreChain.

## 2. Scope & Positioning

KoreBridge **is**:

- The Bitcoin↔Fiat bridge relay (see `BitcoinFiatBridgeRelayService`).
- The cross-chain bridge and orchestration surface.
- The blockchain anchoring service for bridge events.
- The certificate-authenticated perimeter for partner chain nodes.

KoreBridge **is not**:

- A custodial wallet. Balances on either side are owned by KoreVault or
  the referenced chain, not KoreBridge.
- An exchange. Exchange integrations live in Binance/OKX/Kraken modules.
- A compliance engine. Compliance rules are applied via `Common.Fabric.Compliance`.

## 3. Architecture

```
   KoreNet.API ─▶ ┌──────────────────────────────┐
                  │      KoreBridge.Module       │
  Orchestrator ─▶│                               │
                  │  BitcoinFiatBridgeRelay       │
                  │  CrossChainBridgeService      │
                  │  CrossChainOrchestration      │
                  │  BlockchainAnchoringService   │
                  │  SignalR Hubs                 │
                  └──────────┬───────────────────┘
                             │
             ┌───────────────┼────────────────┐
             ▼               ▼                ▼
        KoreVault         LICK         KoreChain + public chains
```

HTTP/1.1 + HTTP/2 are both enabled (see `Program.cs` Kestrel config). The
module authenticates partner chain nodes via client certificates
(`AddAuthentication().AddCertificate(...)`) and integrates Azure Key
Vault, Event Grid, and SignalR (MessagePack).

## 4. Key Concepts

**Bridge Session.** A bounded lifecycle that wraps a single bridge
operation: origin, destination, value, corridor, LICK signature, status.

**Bitcoin–Fiat Relay.** The specific path that takes BTC received at a
bridge-controlled address, debits the corresponding vault, and issues
the fiat leg to the destination rail (or vice versa).

**Cross-Chain Orchestration.** A multi-step flow (e.g.,
`wrap → transfer → unwrap`) executed under a single bridge session.

**Blockchain Anchor.** A bridge-specific anchor record committed to
KoreChain; public-chain anchors (BTC/ETH/TRON) are delegated to the
KoreChain validator network.

**Corridor.** A permitted `(origin_chain, destination_chain_or_rail)`
pair with associated policy (caps, velocity, counterparties).

## 5. Public Interfaces

### 5.1 REST

- `POST /api/bridge/btc-fiat/relay` — kick off a BTC-fiat relay.
- `POST /api/bridge/cross-chain/swap` — cross-chain swap.
- `GET /api/bridge/sessions/{id}` — read session state.
- `POST /api/bridge/anchor` — manual anchor for audit.

### 5.2 gRPC (`korebridge.proto`, `cross_chain_bridge.proto`)

- `OpenSession`, `StepSession`, `CloseSession`, `AnchorEvent`,
  `GetSession`.

### 5.3 SignalR

- `/hubs/bridge` — live session events for portals.

## 6. Security & Compliance

- Partner chain nodes authenticate with client certificates; ClientCertificateMode = `AllowCertificate`.
- Every bridge step is LICK-signed.
- Corridor policy is evaluated before step dispatch.
- Sentinel observes every step; escalation fires on timeout breach.

## 7. Data & Persistence

PostgreSQL for session state; Event Grid for fan-out; Azure Blob for
raw chain receipts addressed by hash.

## 8. Operations

- **Deployment.** AKS workload with dedicated egress for partner chain
  endpoints.
- **Observability.** Per-corridor success rate, session duration, anchor
  lag, partner-node mTLS failure rate.

## 9. Integration Points

- **Upstream.** KoreOrchestrator.Module, KoreNet.API, AdminPortal.
- **Downstream.** Public chain RPCs (BTC / ETH / TRON / etc.),
  KoreVault.Module, LICK.Module, KoreChain, Event Grid, Key Vault.

## 10. References

- `KoreBridge.Module/Services/BitcoinFiatBridgeRelayService.cs`
- `KoreBridge.Module/Services/CrossChainBridgeService.cs`
- `KoreBridge.Module/Services/CrossChainOrchestrationService.cs`
- `KoreBridge.Module/Services/BlockchainAnchoringService.cs`
- `KoreBridge.Module/Controllers/BitcoinFiatBridgeController.cs`
- `KoreBridge.Module/Protos/`
- `BridgeDeployment.Module/`, `ChainDeployment.Module/`

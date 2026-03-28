Universal Liquidity Ledger (ULL) – Implementation and Settings

Overview
- ULL is implemented across LICK.Module and KoreNet.API with:
  - ULL Liquidity Engine (3.1) for quantum liquidity mirroring
  - MASL/QCE aggregation operators (3.2)
  - Gyro rebalancer (3.3)
- Settings are bound via ULL section and can be surfaced via Helm env (ULL__*).
- MT103 generation includes KoreID in Field 70 and PDF confirmations are auto-generated.

Key Components
- LICK.Module
  - Abstractions:
    - IULLLiquidityEngine
    - IULLAggregationOperators
    - IGyroRebalancer
    - IConsensusGammaProvider
    - IQuantumComplianceSigmaProvider
  - Services:
    - ULLLiquidityEngine
    - ULLAggregationOperators
    - GyroRebalancer
    - DefaultProviders
  - Models:
    - AssetLiquidityInput
    - LiquidityPoolResult
    - InstitutionLiquidity
    - MASLParams
    - QceParams
    - QceResult
    - GyroParams
    - RebalancePlan
  - LiquidityService entry point calls ULL snapshot when enabled.

- KoreNet.API
  - DI/Configuration binding in Program.cs for ULL Settings and providers
  - TransferHandler invokes liquidity checks/audit under ULL
  - SwiftMt103Service builds MT103 with KoreID in Field 70
  - PdfConfirmationService creates payment confirmation PDFs

- Common.Fabric
  - ULLSettings provides Enabled, BaselRiskWeights, DecayLambdas, SigmaQce defaults
  - KoreIdService generates KoreID for inclusion in MT103 and audit

Configuration
appsettings.json (KoreNet.API)
{
  "ULL": {
    "Enabled": true,
    "DefaultSigmaQce": 0.15,
    "BaselRiskWeights": {
      "Cash": 0.0,
      "Sovereign": 0.2,
      "Bank": 0.2,
      "Corporate": 1.0,
      "Equity": 1.2,
      "Crypto": 1.5
    },
    "DecayLambdas": {
      "Overnight": 0.8,
      "ShortTerm": 0.5,
      "LongTerm": 0.2
    }
  }
}

Helm exposure (values.yaml excerpts)
env:
  - name: ULL__Enabled
    value: "true"
  - name: ULL__DefaultSigmaQce
    value: "0.15"
  - name: ULL__BaselRiskWeights__Cash
    value: "0.0"
  - name: ULL__BaselRiskWeights__Sovereign
    value: "0.2"
  - name: ULL__BaselRiskWeights__Bank
    value: "0.2"
  - name: ULL__BaselRiskWeights__Corporate
    value: "1.0"
  - name: ULL__BaselRiskWeights__Equity
    value: "1.2"
  - name: ULL__BaselRiskWeights__Crypto
    value: "1.5"
  - name: ULL__DecayLambdas__Overnight
    value: "0.8"
  - name: ULL__DecayLambdas__ShortTerm
    value: "0.5"
  - name: ULL__DecayLambdas__LongTerm
    value: "0.2"

Verification Checklist
- Build and tests
  - dotnet build
  - dotnet test (if test projects present)
- ULL audit
  - Trigger liquidity operation that calls ULL engine (ComputeUllSnapshot)
  - Confirm structured log event “ULLSnapshotComputed” with value and parameters
- Payments
  - Execute payment via API endpoints or integration path
  - Confirm:
    - MT103 Field 70 contains KoreID from KoreIdService
    - Domestic vs international classification (ZA is domestic)
    - PDF is generated and stored/emitted by PdfConfirmationService
- Config
  - Toggle ULL__Enabled to verify path selection
  - Adjust BaselRiskWeights and DecayLambdas to see expected effect on snapshots

Operational Notes
- No mocks/stubs in production; ensure real providers are active
- Ingress requires TLS and HTTP2/gRPC annotations; bind to wildcardcloudcert/korenetvip secrets
- Image tag policy: 77777.7.7 for production across all services
- Deploy with Helm umbrella release “korenet” into namespace “default” on cluster akskoreneet

Troubleshooting
- If ImagePullBackOff: verify korenetsacr.azurecr.io images at tag 77777.7.7
- If TLS issues: confirm secrets exist and ingress annotations target HTTP2/gRPC where needed
- If KoreID missing on MT103: validate KoreIdService is invoked and Field 70 mapping remains intact
- If ULL logs missing: ensure ULL__Enabled=true and DI registrations are active

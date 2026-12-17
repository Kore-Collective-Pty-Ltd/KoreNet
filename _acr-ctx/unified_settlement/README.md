# unified_settlement — ISO20022-DLT-UNIFIED-SETTLEMENT-001

Implements the unified beneficiary routing and settlement fix spec
(`spec/iso20022_dlt_unified_settlement_001.json`) for KoreNet.

## What it enforces

- **Schema-based pacs.008 parsing only.** Positional line parsing
  (e.g. "line 86" beneficiary assumptions) is prohibited.
- **Independent economic vs settlement party resolution.** `UltmtDbtr`/
  `UltmtCdtr` are economic parties; `Dbtr`/`Cdtr`/`CdtrAcct`/`CdtrAgt` are
  settlement parties. Ultimate parties never override immediate ones; a
  wallet address never overrides creditor identity.
- **Verified roots only.** Bank roots, DLT networks, assets, contracts and
  bridges must be present and verified in their registries — unknown means
  blocked.
- **Maker-checker authorization** bound to a fingerprint of every
  authorization-sensitive field; any change (route, rail, amount, currency,
  asset, network, beneficiary, account, wallet, contract) invalidates it.
- **Automatic route selection only.** No automatic submission, no
  cross-rail / cross-network / bank↔DLT fallback.
- **Settlement requires authenticated external confirmation + KoreLedger
  reconciliation.** Transaction hashes, mempool presence, internal ledger
  entries and Genesis enrollment never count as settlement.
- **DLV/PvP and bridge legs must be fully final** — one leg final is never
  settled.
- **Fail-closed.** Missing providers/registries block rather than approve;
  every block emits a structured error event to the correct Service Bus
  topic and Teams channel with the required error fields.

## Usage

```python
from unified_settlement import UnifiedSettlementEngine, SettlementInstruction, load_spec

engine = UnifiedSettlementEngine(
    spec=load_spec(),
    bank_registry=...,      # BankRootRegistry
    dlt_registry=...,       # DLTRegistry
    compliance=...,         # ComplianceProvider (required — fails closed)
    evidence_verifier=...,  # EvidenceVerifier (required for settlement)
    ledger=...,             # KoreLedger adapter (required for SETTLED)
    bank_gateway=...,
    dlt_gateway=...,
    finality_provider=...,
    event_bus=lambda topic, payload: publish_to_service_bus(topic, payload),
    teams=lambda channel, payload: post_to_teams(channel, payload),
)

res = engine.ingest(SettlementInstruction(origin="ISO20022", payload=pacs008_xml))
```

## Production gate

`paymentSubmission.enabled` and `scope.productionActivation` are both `false`
in the committed spec. Submission is impossible until the productionGate
checklist is satisfied — that gate is a governance act, not a code flag.

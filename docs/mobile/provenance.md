# KoreNet Mobile — Provenance Contract

Every balance, status and evidence item displayed in the app must carry
`DataProvenance` (`Models/Provenance.cs`):

```json
{
  "sourceSystem": "BANK_API",
  "provider": "STANDARD_BANK",
  "environment": "PRODUCTION",
  "evidenceType": "ACCOUNT_STATEMENT",
  "verified": true,
  "capturedAt": "…",
  "externalReference": "…",
  "correlationId": "…",
  "agentDeployment": "BANK_HOSTED"
}
```

## Source systems

`KoreNetLedger`, `KoreNetShadowLedger`, `BankApi`, `BankStatement`,
`BlockchainRpc`, `CustodianApi`, `SettlementEngine`, `ReconciliationEngine`,
`Agent`, `Manual`, `Simulator`, `TestHarness`, `Unknown`.

## Display labels (`ProvenanceDisplay.ToLabel`)

| Source | Label |
|---|---|
| BankApi + verified | Bank-confirmed (API) |
| BankStatement | Bank statement |
| KoreNetLedger | KoreNet ledger |
| KoreNetShadowLedger | KoreNet shadow ledger |
| BlockchainRpc + verified | On-chain confirmed |
| SettlementEngine | KoreNet settlement engine |
| Agent (bank-hosted) | Bank-hosted agent |
| Agent (KoreNet-hosted) | KoreNet-hosted adapter (not bank-side) |
| Manual | Manual confirmation |
| Simulator/TestHarness | Simulated |
| null/Unknown | Unverified |

## The rule

A KoreNet-hosted service named after a bank is **not** bank-side evidence.
`AgentDeployment.BankHosted` is required for an agent report to count as
bank-side. `IsExternalBankEvidence` is the single guardrail predicate —
anything `false` must not be presented as externally confirmed anywhere.

## Backend requirement

The mobile contract assumes backend responses include `provenance` blocks.
Where they don't yet, the app must show `Unverified` — never fill provenance
in locally.

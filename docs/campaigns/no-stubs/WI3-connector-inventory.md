# WI3 — Connector / adapter inventory (CAMPAIGN-NO-STUBS-COMPLETION-001)

Classification:

- **REAL**: makes a real upstream call; success comes only from the upstream response.
- **FAIL-CLOSED**: no upstream is wired, so the code refuses. It throws, returns `Success=false`, or reports `NOT_CONFIGURED`.
- **STUB**: fabricates IDs, balances, confirmations, signatures or `Success=true` with no upstream evidence.

`Scripts/connector_inventory.py` produces the heuristic lead list (107 files as of this commit). This table holds the reviewed verdicts. Files not listed have not been manually reviewed. They are handled by WI7 or flagged as open.

## Remediated in this work item (STUB → FAIL-CLOSED)

| Component | Was | Now |
|---|---|---|
| `Sentinel/Core/Services/Integration/IBankingIntegrationService.cs` — Barclays Quantum, Investec, Standard Bank, FNB, Nedbank transfers | GUID `TransferId`, `Success=true` and an invented settlement ETA, with no bank call. Barclays also reported "NTRU-HRSS-701 quantum secured" from a stub that always returned success. | `Success=false`. No reference is issued. The error log states that no connector is wired. The fake NTRU stub was removed. |
| same — SEPA | GUID `SEPAReference`, `Success=true` | `Success=false`, empty reference |
| same — SWIFT MT103 | REAL Alliance gateway call, but the response listed fabricated `IntermediaryBanks` (`SWIFT_HUB_1`, `CORRESPONDENT_BANK`) | Fabricated intermediaries removed. The reference comes only from the gateway `messageReference`. |
| same — balance check | REAL bank API, but `Success` was never set and the currency silently defaulted to `ZAR` | `Success=true` only after a parsed bank response. A missing currency throws. |
| `CryptoHostService.Module/Services/CryptoHostServiceService.cs` — key generation, revoke, rotate, backup, restore, transaction signing, multi-sig init/add/finalise, HD wallet master key | `pk_<guid>`, `sig_<guid>`, `xpub_<guid>`, `encrypted_<guid>`. The signing path persisted a row with `Status="Signed"`. Revoke, rotate and restore returned `true` after only writing an audit entry. | `NotSupportedException`: no KMS/HSM custody provider is wired. No row is persisted and no key material is fabricated. |
| same — 2FA enable/disable/verify | Enable/disable returned `true` after an audit entry. Verify accepted **any** code of 6+ characters. | Enable/disable throw (no TOTP/WebAuthn provider). Verify always returns `false`. |
| same — `GetPublicKeyAsync` unknown key | Returned the fabricated `pk_{keyId}` | `KeyNotFoundException` |
| same — `ValidateAddressAsync` unknown chain | `IsValid=true` | `IsValid=false` |

Tests: `Sentinel.FailClosed.Tests/ConnectorFabricatedSuccessFailClosedTests.cs`.

## Reviewed — REAL or already FAIL-CLOSED (no change)

| Component | Verdict | Evidence |
|---|---|---|
| `Rails.Module/Services/RailsService.cs` (RTGS/PASA/SWIFT/XBRD) | REAL | HTTP to KoreChain; UETR canonical; duplicate-execution guard; acceptance recorded as `TransportAck` only |
| `Common.Fabric/Services/InvestecOpenBankingService.cs` | REAL | OAuth2 and transfer calls to the Investec API with `EnsureSuccessStatusCode`; payment status `PENDING`, not settled |
| `KoreReconcile.Services/Connectors/GenericHttpBankConnector.cs` | REAL | `Success` is set only after a parsed HTTP response |
| `RailSync.Module/Services/SwiftGpiExternalTracker.cs` | FAIL-CLOSED | Returns `NOT_CONFIGURED` without an API key; never simulates ACSC |
| `Treasury.Module/Services/TreasuryCryptoService.cs` Fedwire ack | FAIL-CLOSED | Refuses a simulated acknowledgement without a rail status poll (W24) |
| `CryptoHostService.Module` address generation | FAIL-CLOSED | `GenerateAddress` already throws without an HD-wallet provider |
| `KoreNet.API/Services/JpmBankService.cs`, `NvcTrustBankService.cs` | INTERNAL | `Success` reflects internal vault-service and ULL broadcast results, not a bank confirmation |

## Open leads (not reviewed in WI3; carried into WI7)

These are the high-signal files from the heuristic scan. Most hits are local correlation and audit IDs (`UV-`, `QH-`, `LICK-` prefixes), not upstream evidence. Each one still needs per-file review:
`Common.Fabric/Services/LedgerAssertion/*`, `Common.Fabric/Services/LedgerSyncOrchestrator.cs`,
`Common.Fabric/Services/TreasuryCryptoPurchase/*`, `KoreNet.API/Controllers/BankBridgeController*.cs`
(document IDs only), `RailSync.Module/Services/LickService.cs`, `Sentinel/Core/Services/VaultBankWithdrawalService.cs`,
`Common.Fabric/Services/Swift*Orchestrator.cs`, `Common.Fabric/Services/GlobalRail*Orchestrator.cs`.

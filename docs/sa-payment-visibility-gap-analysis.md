# South Africa Payment Visibility Stack - Gap Analysis

**Document Version:** 1.0.0
**Date:** 2026-02-15
**Author:** KoreNet Engineering
**Classification:** INTERNAL - PRODUCTION

---

## 1. Executive Summary

This document presents a full gap analysis of the South Africa payment visibility stack within KoreNet, covering BankservAfrica EFT/RTC integration, SAMOS settlement reconciliation, core ledger posting verification, compliance hold detection, channel sync validation, and visibility state tracking.

**Critical Finding:** While KoreNet has foundational PASA rail execution infrastructure (`PasaRailExecutionService`), SAMOS settlement clients (`MinimalSamosSettlementClient`), and reconciliation data models (`KoreReconcile.Data`), there are significant gaps in SA-specific payment lifecycle visibility. The system lacks unified state tracking for ZAR domestic payments, has no BankservAfrica return reason parsing, missing suspense account detection, absent compliance hold flag mapping, no value date validation against SAST business calendar, and incomplete telemetry coverage across PASA rail transitions.

---

## 2. Current State Assessment

### 2.1 BankservAfrica EFT/RTC Integration

**What Exists:**
- `PasaRailExecutionService` (Common.Fabric/SettlementTruth) defines gateway configs for EFT, RTC, PayShap, SASWITCH
- Gateway URLs configured: `eft.bankservafrica.com`, `rtc.bankservafrica.com`, `payshap.bankservafrica.com`
- Helm values define PASA rail gateway environment variables in `omnifinal-mx` chart
- Bank overlays (FNB, ABSA, Standard Bank, Nedbank, Capitec) declare SARB_SAMOS and REAL_TIME_CLEARING capabilities

**Gaps Identified:**
| Gap ID | Description | Severity |
|--------|-------------|----------|
| BSA-001 | No BankservAfrica EFT return reason code parsing (PASA codes R01-R99) | CRITICAL |
| BSA-002 | No EFT batch file reconciliation (NACHA/ISO 20022 response parsing) | HIGH |
| BSA-003 | RTC rejection callback handling absent - no structured reason extraction | CRITICAL |
| BSA-004 | No PayShap proxy resolution failure detection | MEDIUM |
| BSA-005 | SASWITCH card-based debit order return handling missing | LOW |
| BSA-006 | No EFT cutoff time enforcement (16:00 SAST for same-day) | HIGH |

### 2.2 SAMOS Settlement Reconciliation

**What Exists:**
- `MinimalSamosSettlementClient` (Fabric.Data/Services) executes SAMOS transfers via Universal Settlement API
- `RealTreasuryTransferService` routes ZAR domestic transfers via SAMOS when SWIFT BIC contains "ZA"
- `SettlementIntegrationService` (KoreOrchestrator.Module) maps (ZAR, ZA) -> "SAMOS" rail
- SARB compliance config defines SAMOS endpoint and reporting requirements

**Gaps Identified:**
| Gap ID | Description | Severity |
|--------|-------------|----------|
| SAM-001 | No SAMOS settlement reference reconciliation against SARB daily reports | CRITICAL |
| SAM-002 | No SAMOS settlement finality timestamp validation | HIGH |
| SAM-003 | Missing SAMOS batch position netting verification | HIGH |
| SAM-004 | No SARB SAMOS daily report XML parsing (regulatory requirement) | CRITICAL |
| SAM-005 | Settlement status polling absent - relies on synchronous response only | MEDIUM |
| SAM-006 | No SAMOS liquidity position monitoring | MEDIUM |

### 2.3 Core Ledger Posting Verification

**What Exists:**
- APO visibility pipeline: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
- CoreLedger states: PENDING -> POSTED -> SETTLED
- KoreLedger states: SYNCED -> ANCHORED -> VERIFIED
- Sentinel detects POSTED + spendable=false + legal_hold=null condition

**Gaps Identified:**
| Gap ID | Description | Severity |
|--------|-------------|----------|
| LPV-001 | No debit-credit balance proof verification per settlement batch | CRITICAL |
| LPV-002 | No double-posting detection (same KoreID posted twice) | HIGH |
| LPV-003 | Missing ledger hash chain continuity verification | HIGH |
| LPV-004 | No POSTED -> SETTLED transition timeout enforcement for ZAR rails | MEDIUM |
| LPV-005 | Nostro account balance reconciliation against bank statement (MT950) absent | CRITICAL |

### 2.4 Compliance Hold Detection

**What Exists:**
- `RegulatoryComplianceService` validates SARB compliance
- SARB compliance YAML defines AML, KYC, OFAC screening
- MLG.AnomalyHunt detects hold statuses: COMPLIANCE, OPS REVIEW, HOLD, SUSPENSE, BLOCKED, AML, FRAUD
- Sentinel escalation tiers handle compliance notices (Tier 3)

**Gaps Identified:**
| Gap ID | Description | Severity |
|--------|-------------|----------|
| CHD-001 | No structured compliance hold flag mapping (FIC Section 29/29A, SARB Directive) | CRITICAL |
| CHD-002 | No compliance hold duration tracking per regulation type | HIGH |
| CHD-003 | Missing FIC suspicious activity report auto-generation on hold trigger | HIGH |
| CHD-004 | No PEP escalation workflow specific to SARB requirements | MEDIUM |
| CHD-005 | Compliance hold release audit trail incomplete - no release authorization chain | HIGH |

### 2.5 Channel Sync Validation

**What Exists:**
- PASA rail crossing states: INITIATED -> SUBMITTED -> ACKNOWLEDGED -> CLEARING -> SETTLED -> COMPLETED
- Node desk verification service tracks rail state
- ULL hub node broadcast on settlement confirmation
- Sentinel monitors for ACK_EXISTS_FUNDS_RECEIVED condition

**Gaps Identified:**
| Gap ID | Description | Severity |
|--------|-------------|----------|
| CSV-001 | No PASA rail state vs internal ledger state synchronization check | CRITICAL |
| CSV-002 | No channel divergence detection (rail says SETTLED, ledger says PENDING) | CRITICAL |
| CSV-003 | Missing multi-rail consistency check (EFT + RTC for same beneficiary) | MEDIUM |
| CSV-004 | No real-time PASA callback webhook state reconciliation | HIGH |
| CSV-005 | ULL broadcast confirmation not validated against rail settlement proof | HIGH |

### 2.6 Visibility State Tracking

**What Exists:**
- In-memory crossing state storage in PasaRailExecutionService (Dictionary)
- KoreReconcile.Data has transaction state machine (NEW, various states)
- Sentinel tracks escalation states per case
- OmniView provides transaction visibility queries

**Gaps Identified:**
| Gap ID | Description | Severity |
|--------|-------------|----------|
| VST-001 | No unified SA payment visibility state model spanning all rails | CRITICAL |
| VST-002 | In-memory state storage in PasaRailExecutionService - not persistent | CRITICAL |
| VST-003 | No state transition event emission to Service Bus for downstream consumers | HIGH |
| VST-004 | Missing state history (only current state stored, no transition log) | HIGH |
| VST-005 | No visibility dashboard specific to ZAR/SA payment corridors | MEDIUM |

---

## 3. Architecture - Current vs Target

### 3.1 Current Flow (Simplified)

```
[KoreNet API] -> [TransferHandler] -> [RealTreasuryTransferService]
                                            |
                                    (ZAR+ZA BIC?)
                                     /          \
                               [SAMOS]        [SWIFT]
                                 |
                    [MinimalSamosSettlementClient]
                                 |
                    [Universal Settlement API]
                                 |
                          (Response)
                                 |
                    [Audit Log] -> [Done]

    ** NO visibility state tracking **
    ** NO reconciliation checkpoint **
    ** NO return reason parsing **
    ** NO compliance hold detection **
    ** NO channel sync validation **
```

### 3.2 Target Flow (With SA Payment Visibility Module)

```
[KoreNet API] -> [TransferHandler] -> [SAPaymentVisibilityService]
                                            |
                                    [State: INITIATED]
                                    [Telemetry: sa.payment.initiated]
                                    [Audit: immutable log entry]
                                            |
                                    [BankservAfricaEftRtcService]
                                    [State: SUBMITTED_TO_RAIL]
                                    [Telemetry: sa.payment.submitted]
                                            |
                                    (Rail Response)
                                     /          \
                              [ACK]          [REJECT]
                               |                |
                    [State: ACKNOWLEDGED]  [ReturnReasonParser]
                    [Telemetry: ack]       [State: RETURNED]
                               |           [Telemetry: returned]
                    [SamosReconciliationService]
                    [State: CLEARING]
                    [Telemetry: clearing]
                               |
                    [ComplianceHoldDetector]
                     /                    \
              [No Hold]              [Hold Detected]
                 |                   [State: COMPLIANCE_HELD]
                 |                   [Telemetry: compliance.hold]
                 |                   [FIC Report Generated]
                 |                        |
                 |                   [Hold Released]
                 |                   [State: HOLD_RELEASED]
                 |                        |
                 +------------------------+
                               |
                    [State: SETTLED]
                    [ValueDateValidator] -> validates against SAST calendar
                    [Telemetry: settled]
                               |
                    [LedgerPostingVerifier]
                    [State: POSTED]
                    [Telemetry: posted]
                    [Debit-Credit Balance Proof]
                               |
                    [ChannelSyncValidator]
                    [State: RECONCILED]
                    [Telemetry: reconciled]
                    [PASA state == Ledger state confirmed]
                               |
                    [SuspenseAccountDetector]
                    (Parallel check at every state)
                               |
                    [ImmutableAuditLogger]
                    (SHA256 hash chain per entry)
                    (Azure Blob Storage archive)
                               |
                    [Azure Service Bus Events]
                    (korenet.sa.payment.visibility topic)
                               |
                    [Grafana Dashboard]
                    (Real-time ZAR corridor metrics)
```

---

## 4. Corrective Actions Summary

| Gap ID | Corrective Service | Module |
|--------|-------------------|--------|
| BSA-001, BSA-003 | `BankservAfricaReturnReasonParser` | SAPaymentVisibility |
| SAM-001, SAM-004 | `SamosReconciliationService` | SAPaymentVisibility |
| LPV-001, LPV-002 | `LedgerPostingVerificationService` | SAPaymentVisibility |
| CHD-001, CHD-002 | `ComplianceHoldDetectionService` | SAPaymentVisibility |
| CSV-001, CSV-002 | `ChannelSyncValidationService` | SAPaymentVisibility |
| VST-001, VST-003 | `SAPaymentVisibilityStateService` | SAPaymentVisibility |
| BSA-006 | `ValueDateValidationService` | SAPaymentVisibility |
| LPV-003 | `SuspenseAccountDetectionService` | SAPaymentVisibility |

---

## 5. Risk Assessment

**Impact if unaddressed:**
- Regulatory non-compliance with SARB reporting requirements (SAM-004)
- Funds trapped in suspense without detection (LPV-001, CHD-001)
- Silent payment failures with no return reason visibility (BSA-001)
- Reconciliation breaks between PASA rail and internal ledger (CSV-001)
- Audit trail gaps violating FIC Act Section 22 retention requirements (VST-004)

**Recommended Priority:** IMMEDIATE - all CRITICAL gaps must be addressed before next SARB audit cycle.

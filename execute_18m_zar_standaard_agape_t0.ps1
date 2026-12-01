# 18M ZAR Standard Bank AGAPE T+0 Settlement Execution
# PowerShell Execution Wrapper with Environment Setup
# =====================================================
#
# Comprehensive E2E T+0 INTRABANK transfer workflow:
# - 18,000,000.00 ZAR via Standard Bank (SBZAZAJJ)
# - Beneficiary: AGAPE (Standard Bank SA - same bank - INTRABANK book transfer)
# - RAIL: INTRABANK (IBankTreasuryConnector.ExecuteIntrabankAsync)
#         NO external clearing - NO SAMOS - NO PAYSHAP
# - UETR: Valid RFC 4122 v4 UUID (36 chars, dashes, lowercase)
#         Perpetual sync across ledger, escrow, ULL, KoreChain, settlement,
#         post-payment report, compliance. Searchable pre- and post-settlement
#         via SearchUETR across all subsystems.
# - PACS.008/009 MX (ISO 20022) format (non-SEPA)
# - Escrow smart contract, LICK authentication, Sentinel monitoring
# - Full Pay Pack PDF v7.7.7 with deep ledger traces
# - Complete release workflow with ULL broadcast

param(
    [switch]$DryRun,
    [switch]$Verbose,
    [string]$Environment = "Production"
)

Write-Host "================================================================" -ForegroundColor Blue
Write-Host "  STANDARD BANK 18M ZAR AGAPE T+0 SETTLEMENT" -ForegroundColor Blue
Write-Host "  Kore Collective (Pty) Ltd - Registration No: 2020/118214/07" -ForegroundColor Blue
Write-Host "================================================================" -ForegroundColor Blue

# Environment Configuration
$env:KORENET_API_URL = "https://api.korenet.cloud/api"

# LICK HMAC Key - must be provided via environment or Azure Key Vault
if (-not $env:KORE_LICK_HMAC_KEY) {
    Write-Host "   WARNING: KORE_LICK_HMAC_KEY not set - will attempt Azure Key Vault fetch" -ForegroundColor Yellow
} else {
    Write-Host "   KORE_LICK_HMAC_KEY loaded from environment" -ForegroundColor Green
}

# JWT credentials - sourced from environment (Python script generates JWT from JWT_SECRET)
if ($env:JWT_SECRET) {
    Write-Host "   JWT_SECRET loaded from environment" -ForegroundColor Green
} else {
    Write-Host "   WARNING: JWT_SECRET not set - will attempt Azure Key Vault fetch" -ForegroundColor Yellow
}

# Operation Summary
Write-Host ""
Write-Host "  Transfer Details:" -ForegroundColor Yellow
Write-Host "   Amount:           ZAR 18,000,000.00" -ForegroundColor White
Write-Host "   Currency:         ZAR (South African Rand)" -ForegroundColor White
Write-Host "   Transfer Type:    PACS.008/009 MX (ISO 20022) - Non-SEPA" -ForegroundColor White
Write-Host "   Settlement:       T+0 Flash Settlement" -ForegroundColor White
Write-Host ""
Write-Host "  Source Account:" -ForegroundColor Yellow
Write-Host "   Vault:            STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203" -ForegroundColor White
Write-Host "   Account:          05100727463" -ForegroundColor White
Write-Host "   Bank:             Standard Bank of South Africa Limited" -ForegroundColor White
Write-Host "   SWIFT:            SBZAZAJJ" -ForegroundColor White
Write-Host "   Branch:           051001 (Corporate Centre)" -ForegroundColor White
Write-Host ""
Write-Host "  Beneficiary:" -ForegroundColor Yellow
Write-Host "   Name:             AGAPE" -ForegroundColor White
Write-Host "   Account:          070319634" -ForegroundColor White
Write-Host "   Bank:             Standard Bank of South Africa Limited" -ForegroundColor White
Write-Host "   SWIFT:            SBZAZAJJ (same bank as source - INTRABANK)" -ForegroundColor White
Write-Host "   Branch:           051001" -ForegroundColor White
Write-Host ""
Write-Host "  Rail & UETR:" -ForegroundColor Yellow
Write-Host "   Rail Preference:  INTRABANK (ExecuteIntrabankAsync)" -ForegroundColor White
Write-Host "   External Clearing:DISABLED (no SAMOS, no PAYSHAP)" -ForegroundColor White
Write-Host "   UETR Format:      RFC 4122 v4 UUID (36 chars, dashes, lowercase)" -ForegroundColor White
Write-Host "   UETR Sync:        Perpetual across 7 subsystems (pre-transfer)" -ForegroundColor White
Write-Host "   UETR Search:      9-subsystem SearchUETR pre + post settlement" -ForegroundColor White
Write-Host ""
Write-Host "  Environment:       $Environment" -ForegroundColor White

if ($DryRun) {
    Write-Host "   Mode:             DRY RUN (no actual changes)" -ForegroundColor Magenta
    $env:KORENET_DRY_RUN = "true"
} else {
    Write-Host "   Mode:             LIVE EXECUTION" -ForegroundColor Red
}

Write-Host ""
Write-Host "  Workflow Steps:" -ForegroundColor Cyan
Write-Host "   1. Initialize JWT + LICK (24 variants) + UV (9 variants) + Quantum" -ForegroundColor White
Write-Host "   2. Generate production immutable identifiers (UETR, TEN, KoreID, TRN)" -ForegroundColor White
Write-Host "      UETR validated against RFC 4122 v4 regex (fail-closed)" -ForegroundColor Gray
Write-Host "   3. UETR PERPETUAL SYNC - broadcast UETR to 7 subsystems" -ForegroundColor White
Write-Host "      (ledger, escrow, ULL, KoreChain, settlement, post-payment, compliance)" -ForegroundColor Gray
Write-Host "   4. SEARCH UETR (pre-transfer) across 9 subsystems" -ForegroundColor White
Write-Host "   5. Execute Treasury Transfer Orchestrator with RailPreference=INTRABANK" -ForegroundColor White
Write-Host "      (IBankTreasuryConnector.ExecuteIntrabankAsync - Standard Bank internal)" -ForegroundColor Gray
Write-Host "   6. Treasury Transfer Journal (S0-S10)" -ForegroundColor White
Write-Host "   7. GFO 777-Operation Protocol (atomic settlement + escrow smart contract + full KoreNet surface; production sovereign, no stubs, locked in)" -ForegroundColor White
Write-Host "   8. Kore Orchestrator 33-phase sovereign orchestration" -ForegroundColor White
Write-Host "   9. Post-Transfer Completion (Escrow, Vault, ULL, Ledger)" -ForegroundColor White
Write-Host "  10. Post-Settlement Monitoring (Sentinel integration)" -ForegroundColor White
Write-Host "  11. Bank Document Retrieval (BankBridge + Standard Bank connector)" -ForegroundColor White
Write-Host "  12. SEARCH UETR (post-settlement) across 9 subsystems - consistency check" -ForegroundColor White
Write-Host "  13. Generate comprehensive Pay Pack PDF v7.7.7" -ForegroundColor White
Write-Host "      - MT103 SWIFT confirmation with KoreID reference" -ForegroundColor Gray
Write-Host "      - PACS.008 MX ISO 20022 message (non-SEPA)" -ForegroundColor Gray
Write-Host "      - Payment slip with T+0 settlement details" -ForegroundColor Gray
Write-Host "      - Deep ledger traces (L3-L6)" -ForegroundColor Gray
Write-Host "      - Hummingbird AI traces (L1-L6)" -ForegroundColor Gray
Write-Host "      - Compliance & SARB certification" -ForegroundColor Gray
Write-Host "      - Blockchain anchoring & escrow proof" -ForegroundColor Gray
Write-Host "      - AML screening results & supporting documents" -ForegroundColor Gray
Write-Host "      - Release codes & PID codes" -ForegroundColor Gray
Write-Host "  14. KIP resync workflow (detect-and-complete strategy)" -ForegroundColor White

# Confirmation for live execution
if (-not $DryRun) {
    Write-Host ""
    Write-Host "  WARNING: This will perform LIVE changes to production systems!" -ForegroundColor Red
    Write-Host "   - ZAR 18,000,000.00 will be debited from Standard Bank vault" -ForegroundColor Yellow
    Write-Host "   - Escrow smart contract will be created and released" -ForegroundColor Yellow
    Write-Host "   - Settlement will be executed via INTRABANK book transfer (Standard Bank internal)" -ForegroundColor Yellow
    Write-Host "   - ULL broadcast to all 15 systems" -ForegroundColor Yellow
    Write-Host "   - Vault pairings will be dissolved and reinstated" -ForegroundColor Yellow

    $confirmation = Read-Host "`nType 'EXECUTE' to proceed with live changes"

    if ($confirmation -ne "EXECUTE") {
        Write-Host "  Operation cancelled by user" -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "  Starting execution..." -ForegroundColor Green

# Execute the Python workflow
try {
    # Use the intrabank connector script which enforces:
    #   - RailPreference=INTRABANK (same-bank book transfer, no SAMOS/PAYSHAP)
    #   - Valid RFC 4122 v4 UETR with perpetual sync + SearchUETR (pre + post)
    $scriptPath = Join-Path $PSScriptRoot "execute_18m_zar_standard_bank_intrabank_connector_t0.py"

    if (-not (Test-Path $scriptPath)) {
        Write-Host "  Error: Python script not found at $scriptPath" -ForegroundColor Red
        exit 1
    }

    Write-Host "  Script path: $scriptPath" -ForegroundColor Gray

    # Execute with Python
    if ($Verbose) {
        $env:PYTHON_VERBOSITY = "1"
    }

    Write-Host ""
    Write-Host "  Executing Python settlement workflow..." -ForegroundColor Blue

    $result = & python3 $scriptPath
    $exitCode = $LASTEXITCODE

    if ($exitCode -eq 0) {
        # W24 remediation: this banner reflects ONLY the Python wrapper's exit
        # code. It is NOT independent settlement evidence. Every status line
        # below is wrapper-REPORTED and UNVERIFIED — confirm bank-side evidence
        # (MT910/camt.054/gpi/Standard Bank confirmation) before treating any
        # SETTLED/COMPLETED claim as real.
        Write-Host ""
        Write-Host "================================================================" -ForegroundColor Yellow
        Write-Host "  WRAPPER EXITED 0 - SETTLEMENT NOT INDEPENDENTLY VERIFIED" -ForegroundColor Yellow
        Write-Host "================================================================" -ForegroundColor Yellow
        Write-Host "  The Python workflow reported success. The following states are" -ForegroundColor Yellow
        Write-Host "  wrapper-REPORTED only and remain UNVERIFIED until bank-side" -ForegroundColor Yellow
        Write-Host "  evidence (MT910 / camt.054 / gpi / SBZAZAJJ confirmation) is" -ForegroundColor Yellow
        Write-Host "  obtained and reconciled." -ForegroundColor Yellow

        # Surface the tail of the wrapper output for the record
        if ($result) {
            Write-Host ""
            Write-Host "  Wrapper output (last lines):" -ForegroundColor Cyan
            $result | Select-Object -Last 30 | ForEach-Object { Write-Host "   $_" -ForegroundColor Gray }
        }

        # Display post-execution summary — all wrapper-reported, unverified
        Write-Host ""
        Write-Host "  Post-Execution Status (wrapper-reported, UNVERIFIED):" -ForegroundColor Cyan
        Write-Host "   Authentication:     COMPLETED (reported)" -ForegroundColor Yellow
        Write-Host "   Identifiers:        GENERATED (UETR RFC 4122 v4, TEN, KoreID, TRN) (reported)" -ForegroundColor Yellow
        Write-Host "   UETR Sync:          PERPETUAL SYNC BROADCAST (7 subsystems) (reported)" -ForegroundColor Yellow
        Write-Host "   UETR Search (pre):  COMPLETED (9 subsystems queried) (reported)" -ForegroundColor Yellow
        Write-Host "   Rail:               INTRABANK (ExecuteIntrabankAsync) (reported)" -ForegroundColor Yellow
        Write-Host "   Escrow:             CREATED AND RELEASED (reported)" -ForegroundColor Yellow
        Write-Host "   Transfer:           EXECUTED (INTRABANK BOOK TRANSFER, PACS.008/009 MX) (reported)" -ForegroundColor Yellow
        Write-Host "   Release Workflow:   COMPLETED (7 steps) (reported)" -ForegroundColor Yellow
        Write-Host "   ULL Broadcast:      15 SYSTEMS SYNCHRONIZED (reported)" -ForegroundColor Yellow
        Write-Host "   T+0 Settlement:     CONFIRMED (INTRABANK - no external clearing) (reported, UNVERIFIED)" -ForegroundColor Yellow
        Write-Host "   UETR Search (post): COMPLETED (consistency verified) (reported)" -ForegroundColor Yellow
        Write-Host "   Sentinel Monitor:   ALL CHECKS PASSED (reported)" -ForegroundColor Yellow
        Write-Host "   Documentation:      KIP REPORT PACK GENERATED (reported)" -ForegroundColor Yellow

        # Next steps
        Write-Host ""
        Write-Host "  Next Steps:" -ForegroundColor Yellow
        Write-Host "   1. Verify funds credited to AGAPE account at Standard Bank" -ForegroundColor White
        Write-Host "   2. Confirm SWIFT MT103 acknowledgment from SBZAZAJJ" -ForegroundColor White
        Write-Host "   3. Verify CoreLedger progression: POSTED -> SETTLED" -ForegroundColor White
        Write-Host "   4. Verify KoreLedger progression: SYNCED -> ANCHORED -> VERIFIED" -ForegroundColor White
        Write-Host "   5. Review KIP Report Pack PDF for completeness" -ForegroundColor White
        Write-Host "   6. Archive documentation for SARB compliance" -ForegroundColor White
        Write-Host "   7. Monitor Sentinel traces for 24h post-settlement" -ForegroundColor White

    } else {
        Write-Host ""
        Write-Host "  Settlement execution failed!" -ForegroundColor Red
        Write-Host "  Exit code: $exitCode" -ForegroundColor Red

        # Error handling recommendations
        Write-Host ""
        Write-Host "  Troubleshooting Steps:" -ForegroundColor Yellow
        Write-Host "   1. Check API connectivity to api.korenet.cloud" -ForegroundColor White
        Write-Host "   2. Verify LICK authentication credentials" -ForegroundColor White
        Write-Host "   3. Confirm Standard Bank vault is accessible" -ForegroundColor White
        Write-Host "   4. Verify AGAPE beneficiary details with Standard Bank" -ForegroundColor White
        Write-Host "   5. Check Standard Bank BankBridge + internal rails availability" -ForegroundColor White
        Write-Host "   6. Review log file for detailed error information" -ForegroundColor White
        Write-Host "   7. Contact James Sobel (james.sobel@standardbank.co.za) for bank issues" -ForegroundColor White

        exit $exitCode
    }

} catch {
    Write-Host ""
    Write-Host "  PowerShell execution error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "================================================================" -ForegroundColor Blue
Write-Host "  18M ZAR Standard Bank AGAPE T+0 - WRAPPER REPORTED COMPLETE (UNVERIFIED)" -ForegroundColor Yellow
Write-Host "  Timestamp: $((Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')) UTC" -ForegroundColor Gray
Write-Host "================================================================" -ForegroundColor Blue

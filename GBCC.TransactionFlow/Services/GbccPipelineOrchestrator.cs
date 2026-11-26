using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// Master pipeline orchestrator that drives transactions through all 7 GBCC layers:
/// L1 Ingestion → L2 Orchestration → L3 Intelligence → L4 Reconciliation →
/// L5 Ledger Authority → L6 Audit → L7 Sovereign/Regulatory
/// </summary>
public interface IGbccPipelineOrchestrator
{
    Task<GbccPipelineResult> ProcessTransactionAsync(IngestTransactionRequest request, CancellationToken ct = default);
    Task<GbccDashboardSummary> GetDashboardSummaryAsync(CancellationToken ct = default);
    Task<GbccTransaction?> GetTransactionDetailAsync(string transactionId, CancellationToken ct = default);
    Task<List<GbccTransaction>> GetAllTransactionsAsync(int limit = 100, CancellationToken ct = default);
}

public class GbccPipelineOrchestrator : IGbccPipelineOrchestrator
{
    private readonly ILogger<GbccPipelineOrchestrator> _logger;
    private readonly IL1IngestionService _ingestion;
    private readonly IL2OrchestrationService _orchestration;
    private readonly IL3IntelligenceService _intelligence;
    private readonly IL4ReconciliationService _reconciliation;
    private readonly IL5LedgerAuthorityService _ledgerAuthority;
    private readonly IL6AuditService _audit;
    private readonly IL7SovereignService _sovereign;
    private readonly IGbccAuthorityService _gbccAuthority;

    public GbccPipelineOrchestrator(
        ILogger<GbccPipelineOrchestrator> logger,
        IL1IngestionService ingestion,
        IL2OrchestrationService orchestration,
        IL3IntelligenceService intelligence,
        IL4ReconciliationService reconciliation,
        IL5LedgerAuthorityService ledgerAuthority,
        IL6AuditService audit,
        IL7SovereignService sovereign,
        IGbccAuthorityService gbccAuthority)
    {
        _logger = logger;
        _ingestion = ingestion;
        _orchestration = orchestration;
        _intelligence = intelligence;
        _reconciliation = reconciliation;
        _ledgerAuthority = ledgerAuthority;
        _audit = audit;
        _sovereign = sovereign;
        _gbccAuthority = gbccAuthority;
    }

    public async Task<GbccPipelineResult> ProcessTransactionAsync(IngestTransactionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GBCC-PIPELINE: Starting 7-layer processing for {TransactionId}", request.TransactionId);

        // ═══════════════════════════════════════════
        // L1 - INGESTION / SIGNAL ADAPTER
        // ═══════════════════════════════════════════
        var ingestResult = await _ingestion.IngestAsync(request, ct);
        if (!ingestResult.Success)
        {
            _logger.LogError("GBCC-PIPELINE: L1 ingestion failed for {TransactionId}: {Error}",
                request.TransactionId, ingestResult.ErrorMessage);
            return ingestResult;
        }

        var transaction = await _ingestion.GetTransactionAsync(request.TransactionId, ct);
        if (transaction == null)
        {
            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = request.TransactionId,
                Layer = "PIPELINE",
                ErrorCode = "TX_NOT_FOUND",
                ErrorMessage = "Transaction not found after ingestion"
            };
        }

        // Record audit for L1
        await _audit.RecordAuditTrailAsync(transaction, "L1_Ingestion_Complete",
            $"Transaction ingested via {request.MessageType}", AuditSeverity.INFO, ct);

        // ═══════════════════════════════════════════
        // L2 - ORCHESTRATION & STATE CONTROL
        // INIT → RECEIVED → DOCUMENTED → RECOGNITION_CANDIDATE
        // ═══════════════════════════════════════════
        var receivedResult = await _orchestration.TransitionToReceivedAsync(transaction, ct);
        if (!receivedResult.Success)
        {
            await _audit.RecordAuditTrailAsync(transaction, "L2_Received_Failed",
                receivedResult.ErrorMessage ?? "Unknown error", AuditSeverity.WARNING, ct);
            return receivedResult;
        }

        var documentedResult = await _orchestration.TransitionToDocumentedAsync(transaction, ct);
        if (!documentedResult.Success)
        {
            await _audit.RecordAuditTrailAsync(transaction, "L2_Documented_Failed",
                documentedResult.ErrorMessage ?? "Unknown error", AuditSeverity.WARNING, ct);
            return documentedResult;
        }

        var recognitionResult = await _orchestration.TransitionToRecognitionCandidateAsync(transaction, ct);
        if (!recognitionResult.Success)
        {
            await _audit.RecordAuditTrailAsync(transaction, "L2_RecognitionCandidate_Failed",
                recognitionResult.ErrorMessage ?? "Unknown error", AuditSeverity.WARNING, ct);
            return recognitionResult;
        }

        await _audit.RecordAuditTrailAsync(transaction, "L2_Orchestration_Complete",
            $"State: {transaction.CurrentState}", AuditSeverity.INFO, ct);

        // ═══════════════════════════════════════════
        // L3 - TRANSACTION INTELLIGENCE (AI)
        // Running SNIFF-SNIFF AI checks
        // ═══════════════════════════════════════════
        var intelligenceResult = await _intelligence.RunIntelligenceChecksAsync(transaction, ct);

        await _audit.RecordAuditTrailAsync(transaction,
            transaction.IntelligenceOutcome == IntelligenceOutcome.OK
                ? "L3_Intelligence_Passed"
                : "L3_Intelligence_Flagged",
            $"Outcome: {transaction.IntelligenceOutcome} - {transaction.IntelligenceNotes}",
            transaction.IntelligenceOutcome == IntelligenceOutcome.OK ? AuditSeverity.INFO : AuditSeverity.WARNING, ct);

        // If intelligence flagged, transition to FLAGGED state
        if (transaction.IntelligenceOutcome != IntelligenceOutcome.OK)
        {
            await _orchestration.TransitionStateAsync(transaction, TransactionState.FLAGGED,
                "L3_INTELLIGENCE", $"Flagged: {transaction.IntelligenceOutcome}", ct);
        }
        else
        {
            // Transition to RECOGNIZED
            await _orchestration.TransitionStateAsync(transaction, TransactionState.RECOGNIZED,
                "L3_INTELLIGENCE", "All AI checks passed", ct);
        }

        // ═══════════════════════════════════════════
        // L4 - RECONCILIATION & BANKING TRUTH
        // Check Bank Confirmation
        // ═══════════════════════════════════════════
        var reconciliationResult = await _reconciliation.CheckBankConfirmationAsync(transaction, ct);

        await _audit.RecordAuditTrailAsync(transaction, "L4_Reconciliation_Check",
            $"Bank status: {transaction.BankStatus}", AuditSeverity.INFO, ct);

        // Update state based on bank status
        if (transaction.IntelligenceOutcome == IntelligenceOutcome.OK)
        {
            if (transaction.BankStatus == BankConfirmationStatus.BANK_CONFIRMED)
            {
                await _orchestration.TransitionStateAsync(transaction, TransactionState.BANK_CONFIRMED,
                    "L4_RECONCILIATION", $"Bank confirmed: {transaction.BankReference}", ct);
            }
            else
            {
                await _orchestration.TransitionStateAsync(transaction, TransactionState.BANK_PENDING,
                    "L4_RECONCILIATION", $"Bank status: {transaction.BankStatus}", ct);
            }
        }

        // ═══════════════════════════════════════════
        // L5 - LEDGER AUTHORITY & PROMOTION
        // Recognition Ledger → (Promotion Engine) → Settlement Ledger
        // ═══════════════════════════════════════════
        var recognitionEntry = await _ledgerAuthority.RecordRecognitionEntryAsync(transaction, ct);

        await _audit.RecordAuditTrailAsync(transaction, "L5_RecognitionEntry_Recorded",
            $"Recognition entry: Dr Pending Economic Value / Cr External Claim Suspense", AuditSeverity.INFO, ct);

        // Evaluate promotion: Bank Confirmed + Audit OK → PROMOTED
        var promotionResult = await _ledgerAuthority.EvaluatePromotionAsync(transaction, ct);

        await _audit.RecordAuditTrailAsync(transaction,
            transaction.PromotionDecision == PromotionDecision.PROMOTED
                ? "L5_Promoted_To_Settlement"
                : "L5_Promotion_Hold",
            $"Decision: {transaction.PromotionDecision} - {transaction.PromotionReason}",
            transaction.PromotionDecision == PromotionDecision.PROMOTED ? AuditSeverity.INFO : AuditSeverity.WARNING, ct);

        if (transaction.PromotionDecision == PromotionDecision.PROMOTED
            && transaction.CurrentState == TransactionState.BANK_CONFIRMED)
        {
            await _orchestration.TransitionStateAsync(transaction, TransactionState.PROMOTED,
                "L5_LEDGER_AUTHORITY", "Promoted to Settlement Ledger", ct);
        }

        // ═══════════════════════════════════════════
        // L6 - AUDIT & FORENSIC IMMUTABILITY
        // Anchor hash and generate proof pack
        // ═══════════════════════════════════════════
        await _audit.AnchorHashAsync(transaction, ct);
        await _audit.GenerateProofPackAsync(transaction, ct);

        // ═══════════════════════════════════════════
        // L7 - SOVEREIGN / POLICY / REGULATORY
        // Enforce Recognition != Settlement, GAAP/IFRS compliance
        // ═══════════════════════════════════════════
        var complianceResult = await _sovereign.EnforceRegulatoryComplianceAsync(transaction, ct);

        await _audit.RecordAuditTrailAsync(transaction,
            transaction.IsRegulatoryCompliant
                ? "L7_Regulatory_Compliant"
                : "L7_Regulatory_Violation",
            $"Compliant: {transaction.IsRegulatoryCompliant} - Frameworks: {string.Join(", ", transaction.ApplicableFrameworks)}",
            transaction.IsRegulatoryCompliant ? AuditSeverity.INFO : AuditSeverity.CRITICAL, ct);

        // ═══════════════════════════════════════════
        // GBCC Authority - SLA enforcement
        // ═══════════════════════════════════════════
        await _gbccAuthority.EnforceSlaAsync(transaction, ct);

        // Final audit anchor
        await _audit.AnchorHashAsync(transaction, ct);

        _logger.LogInformation(
            "GBCC-PIPELINE: Completed 7-layer processing for {TransactionId}. State: {State}, Ledger: {Ledger}, Promotion: {Promotion}, Compliant: {Compliant}",
            transaction.TransactionId, transaction.CurrentState, transaction.LedgerAssignment,
            transaction.PromotionDecision, transaction.IsRegulatoryCompliant);

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "PIPELINE-COMPLETE",
            Message = $"7-layer processing complete. State: {transaction.CurrentState}, Ledger: {transaction.LedgerAssignment}, Promotion: {transaction.PromotionDecision}",
            Details = new Dictionary<string, string>
            {
                ["currentState"] = transaction.CurrentState.ToString(),
                ["ledgerAssignment"] = transaction.LedgerAssignment.ToString(),
                ["promotionDecision"] = transaction.PromotionDecision.ToString(),
                ["intelligenceOutcome"] = transaction.IntelligenceOutcome.ToString(),
                ["bankStatus"] = transaction.BankStatus.ToString(),
                ["isRegulatoryCompliant"] = transaction.IsRegulatoryCompliant.ToString(),
                ["auditHash"] = transaction.AuditHash,
                ["stateTransitions"] = transaction.StateTransitions.Count.ToString(),
                ["auditEntries"] = transaction.AuditEntries.Count.ToString()
            }
        };
    }

    public async Task<GbccDashboardSummary> GetDashboardSummaryAsync(CancellationToken ct = default)
    {
        var allTransactions = await GetAllTransactionsAsync(1000, ct);
        var pendingRecognition = await _ledgerAuthority.GetPendingRecognitionEntriesAsync(ct);
        var settlementEntries = await _ledgerAuthority.GetSettlementEntriesAsync(100, ct);

        // W6 settlement-truth reporting: project the canonical evidence
        // journal once and label every reported state by its true
        // EvidenceClass. Internal promotion/ledger state is never promoted
        // to beneficiary credit or end-to-end completion.
        var truthSnapshot = PaymentTruthReporting.Snapshot();
        var txById = allTransactions
            .GroupBy(t => t.TransactionId, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);

        PaymentTruthReporting.TruthReport? TruthFor(GbccTransaction tx)
            => PaymentTruthReporting.Find(truthSnapshot, tx.Uetr, tx.KoreId, tx.TransactionId);

        var canonicalBacked = 0;
        var beneficiaryCredited = 0;
        foreach (var entry in settlementEntries)
        {
            if (!txById.TryGetValue(entry.TransactionId, out var tx))
            {
                continue;
            }
            var truth = TruthFor(tx);
            if (truth is { RailSettled: true } or { DestinationPosted: true })
            {
                canonicalBacked++;
            }
            if (truth is { BeneficiaryCredited: true })
            {
                beneficiaryCredited++;
            }
        }

        var summary = new GbccDashboardSummary
        {
            TotalTransactions = allTransactions.Count,
            RecognitionLedgerCount = pendingRecognition.Count + settlementEntries.Count,
            RecognitionLedgerPending = pendingRecognition.Count,
            SettlementLedgerCount = settlementEntries.Count,
            SettlementTruthStoreAvailable = truthSnapshot.StoreAvailable,
            SettlementLedgerCanonicalEvidenceCount = canonicalBacked,
            SettlementLedgerBeneficiaryCreditCount = beneficiaryCredited,
            SettlementTruthNote = truthSnapshot.StoreAvailable
                ? "Settlement-ledger entries are internal promotions. Only entries backed by a canonical RailSettlement/DestinationPosting evidence fact are counted as canonical-evidence-backed; beneficiary credit requires authenticated beneficiary-bank evidence and is never minted internally."
                : "Canonical payment-truth store unavailable — all settlement states reported here are UNVERIFIED (fail-closed).",
            FlaggedCount = allTransactions.Count(t => t.IntelligenceOutcome != IntelligenceOutcome.OK),
            BankPendingCount = allTransactions.Count(t => t.BankStatus == BankConfirmationStatus.BANK_PENDING),
            BankConfirmedCount = allTransactions.Count(t => t.BankStatus == BankConfirmationStatus.BANK_CONFIRMED),
            PromotedCount = allTransactions.Count(t => t.PromotionDecision == PromotionDecision.PROMOTED),
            HoldCount = allTransactions.Count(t => t.PromotionDecision == PromotionDecision.HOLD),
            RejectedCount = allTransactions.Count(t => t.CurrentState == TransactionState.REJECTED),
            RecentTransactions = allTransactions.Take(20).Select(t => ToSummary(t, TruthFor(t))).ToList(),
            FlaggedTransactions = allTransactions
                .Where(t => t.IntelligenceOutcome != IntelligenceOutcome.OK || t.PromotionDecision == PromotionDecision.HOLD)
                .Select(t => ToSummary(t, TruthFor(t))).ToList(),
            PendingTransactions = allTransactions
                .Where(t => t.BankStatus == BankConfirmationStatus.BANK_PENDING)
                .Select(t => ToSummary(t, TruthFor(t))).ToList(),
            GeneratedAt = DateTime.UtcNow
        };

        return summary;
    }

    public async Task<GbccTransaction?> GetTransactionDetailAsync(string transactionId, CancellationToken ct = default)
    {
        return await _ingestion.GetTransactionAsync(transactionId, ct);
    }

    public async Task<List<GbccTransaction>> GetAllTransactionsAsync(int limit = 100, CancellationToken ct = default)
    {
        return await _ingestion.GetQueuedTransactionsAsync(limit, ct);
    }

    private static GbccTransactionSummary ToSummary(GbccTransaction tx, PaymentTruthReporting.TruthReport? truth = null)
    {
        var flags = new List<string>();
        if (tx.IntelligenceOutcome != IntelligenceOutcome.OK)
            flags.Add(tx.IntelligenceOutcome.ToString());
        if (tx.BankStatus == BankConfirmationStatus.BANK_PENDING)
            flags.Add("Bank Pending");
        if (tx.PromotionDecision == PromotionDecision.HOLD)
            flags.Add("Hold");

        // W6: label reported state by canonical evidence class. A transaction
        // with an internal settled timestamp but no recorded fact is
        // UNVERIFIED — internal state is never promoted to beneficiary
        // credit or end-to-end completion.
        var canonicalClass = truth?.CanonicalEvidenceClass
            ?? (tx.SettledAt.HasValue ? "UNVERIFIED" : "PENDING_EVIDENCE");

        return new GbccTransactionSummary
        {
            TransactionId = tx.TransactionId,
            CurrentState = tx.CurrentState,
            IntelligenceOutcome = tx.IntelligenceOutcome,
            BankStatus = tx.BankStatus,
            LedgerAssignment = tx.LedgerAssignment,
            PromotionDecision = tx.PromotionDecision,
            Amount = tx.Amount,
            Currency = tx.Currency,
            Flags = flags.Count > 0 ? string.Join(" / ", flags) : "",
            CanonicalEvidenceClass = canonicalClass,
            CreatedAt = tx.CreatedAt,
            UpdatedAt = tx.UpdatedAt
        };
    }
}

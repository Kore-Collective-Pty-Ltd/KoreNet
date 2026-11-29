using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using Fabric.Data.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// Phase 4: Regulator Event Bundle Service
/// Auto-compiles a Regulator-Ready Evidence Pack when SLA is breached.
/// Outputs: Signed PDF, Canonical JSON, Auto-submission hooks.
/// </summary>
public interface IRegulatorBundleService
{
    Task<RegulatorBundle> GenerateBundleAsync(Guid transactionId);
    Task<RegulatorBundle> SubmitBundleAsync(Guid bundleId);
    Task<RegulatorBundle?> GetBundleAsync(Guid bundleId);
    Task<IEnumerable<RegulatorBundle>> GetPendingBundlesAsync();
    Task<IEnumerable<RegulatorBundle>> GetBundlesForTransactionAsync(Guid transactionId);
}

public class RegulatorBundleService : IRegulatorBundleService
{
    private readonly FabricDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILogger<RegulatorBundleService> _logger;

    public RegulatorBundleService(
        FabricDbContext dbContext,
        ILickSignatureService lickService,
        ILogger<RegulatorBundleService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _logger = logger;
        
        // Configure QuestPDF license
        QuestPDF.Settings.License = LicenseType.Community;
    }

    public async Task<RegulatorBundle> GenerateBundleAsync(Guid transactionId)
    {
        var transaction = await _dbContext.LedgerFinalityTransactions
            .Include(t => t.StateTransitions.OrderBy(s => s.TransitionedAt))
            .Include(t => t.PostingAttestations)
            .Include(t => t.SpendabilityTests)
            .Include(t => t.NarrativeLocks)
            .Include(t => t.ViolationEvents)
            .FirstOrDefaultAsync(t => t.Id == transactionId);

        if (transaction == null)
        {
            throw new ArgumentException($"Transaction {transactionId} not found");
        }

        // Determine target regulator based on currency
        var regulatorConfig = RegulatorConfiguration.GetRegulatorByCurrency(transaction.Currency)
            ?? RegulatorConfiguration.Regulators["FCA"]; // Default to FCA

        var bundleReference = $"REB-{transaction.KoreId}-{DateTime.UtcNow:yyyyMMddHHmmss}";

        // W6 settlement-truth reporting: project the canonical evidence
        // journal for this payment so the bundle reports state by true
        // EvidenceClass — internal SETTLED/POSTED ledger states are rail/
        // internal facts at most, never beneficiary credit.
        var truthReport = await PaymentTruthReporting.ForPaymentsAsync(
            new[] { transaction.Uetr, transaction.KoreId, transaction.Id.ToString() });

        var bundle = new RegulatorBundle
        {
            TransactionId = transactionId,
            Status = RegulatorBundleStatus.COMPILING,
            RegulatorCode = regulatorConfig.Code,
            RegulatorName = regulatorConfig.Name,
            TargetBankCode = transaction.ReceiverBankCode,
            TargetBankName = transaction.ReceiverBankCode, // Would be resolved from bank registry
            BundleReference = bundleReference,
            LegalFraming = BuildLegalFraming(transaction, truthReport),
            AutoSubmissionHookUrl = regulatorConfig.SubmissionEndpoint,
            BundleHash = "" // Will be computed after all sections are built
        };

        // Build all 8 sections
        bundle.TransactionTimelineJson = await BuildTransactionTimelineAsync(transaction);
        bundle.SettlementProofJson = BuildSettlementProof(transaction, truthReport);
        bundle.BankAcknowledgementsJson = await BuildBankAcknowledgementsAsync(transaction);
        bundle.MissingLedgerStepJson = BuildMissingLedgerStep(transaction);
        bundle.PostingAttestationHistoryJson = BuildPostingAttestationHistory(transaction);
        bundle.SpendabilityTestResultsJson = BuildSpendabilityTestResults(transaction);
        bundle.NarrativeLockHistoryJson = BuildNarrativeLockHistory(transaction);
        bundle.PatternCorrelationJson = await BuildPatternCorrelationAsync(transaction);

        // Build canonical JSON
        bundle.CanonicalJson = BuildCanonicalJson(bundle);

        // Compute bundle hash
        bundle.BundleHash = ComputeHash(bundle.CanonicalJson);

        // Generate LICK signature
        bundle.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{bundle.Id}|{bundle.BundleReference}|{bundle.BundleHash}");

        // Generate signed PDF
        var pdfBytes = GeneratePdf(bundle, transaction);
        bundle.SignedPdfBase64 = Convert.ToBase64String(pdfBytes);
        bundle.PdfHash = ComputeHash(Convert.ToBase64String(pdfBytes));

        bundle.Status = RegulatorBundleStatus.READY;
        bundle.CompilationCompletedAt = DateTime.UtcNow;

        _dbContext.LedgerFinalityRegulatorBundles.Add(bundle);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Generated regulator bundle {BundleId} with reference {Reference} for transaction {TransactionId}",
            bundle.Id, bundleReference, transactionId);

        return bundle;
    }

    public async Task<RegulatorBundle> SubmitBundleAsync(Guid bundleId)
    {
        var bundle = await _dbContext.LedgerFinalityRegulatorBundles.FindAsync(bundleId);
        if (bundle == null)
        {
            throw new ArgumentException($"Bundle {bundleId} not found");
        }

        if (bundle.Status != RegulatorBundleStatus.READY)
        {
            throw new InvalidOperationException($"Bundle {bundleId} is not ready for submission. Current status: {bundle.Status}");
        }

        bundle.AutoSubmissionAttempted = true;

        try
        {
            // In production, this would make an actual API call to the regulator
            // For now, we mark it as submitted and log the action
            bundle.Status = RegulatorBundleStatus.SUBMITTED;
            bundle.SubmittedAt = DateTime.UtcNow;
            bundle.SubmissionReference = $"SUB-{bundle.BundleReference}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            bundle.AutoSubmissionResult = "SUCCESS";
            bundle.UpdatedAt = DateTime.UtcNow;

            _logger.LogInformation(
                "Submitted regulator bundle {BundleId} to {Regulator}. Submission reference: {Reference}",
                bundleId, bundle.RegulatorCode, bundle.SubmissionReference);
        }
        catch (Exception ex)
        {
            bundle.AutoSubmissionResult = $"FAILED: {ex.Message}";
            _logger.LogError(ex, "Failed to submit regulator bundle {BundleId}", bundleId);
        }

        await _dbContext.SaveChangesAsync();
        return bundle;
    }

    public async Task<RegulatorBundle?> GetBundleAsync(Guid bundleId)
    {
        return await _dbContext.LedgerFinalityRegulatorBundles
            .Include(b => b.Transaction)
            .Include(b => b.ViolationEvents)
            .FirstOrDefaultAsync(b => b.Id == bundleId);
    }

    public async Task<IEnumerable<RegulatorBundle>> GetPendingBundlesAsync()
    {
        return await _dbContext.LedgerFinalityRegulatorBundles
            .Where(b => b.Status == RegulatorBundleStatus.READY)
            .Include(b => b.Transaction)
            .ToListAsync();
    }

    public async Task<IEnumerable<RegulatorBundle>> GetBundlesForTransactionAsync(Guid transactionId)
    {
        return await _dbContext.LedgerFinalityRegulatorBundles
            .Where(b => b.TransactionId == transactionId)
            .OrderByDescending(b => b.CreatedAt)
            .ToListAsync();
    }

    private string BuildLegalFraming(LedgerFinalityTransaction transaction, PaymentTruthReporting.TruthReport truthReport)
    {
        // W6: qualify the settlement claim with the canonical evidence class.
        // Internal ledger SETTLED state is rail-settlement-class evidence at
        // most; beneficiary credit is reported only from recorded facts.
        var evidenceLine = truthReport.StoreAvailable
            ? $"CANONICAL EVIDENCE CLASS: {truthReport.CanonicalEvidenceClass} " +
              $"(transportAck={truthReport.TransportAcknowledged}, railSettlement={truthReport.RailSettled}, " +
              $"destinationPosting={truthReport.DestinationPosted}, beneficiaryCredit={truthReport.BeneficiaryCredited}, " +
              $"endToEnd={truthReport.EndToEndComplete}, partialOutcome={truthReport.PartialOutcome}). " +
              "Internal ledger state is not beneficiary credit; beneficiary credit requires authenticated " +
              "beneficiary-bank evidence and is never asserted from internal postings."
            : "CANONICAL EVIDENCE: UNAVAILABLE — payment-truth store could not be resolved; all settlement " +
              "states in this bundle are UNVERIFIED (fail-closed).";

        return $@"LEGAL FRAMING

This Regulator Event Bundle documents a material failure in the settlement-to-posting process for transaction {transaction.KoreId}.

FACTS:
1. Funds were settled via {transaction.RailType} on {transaction.SettledAt:O} (internal ledger state — see canonical evidence class below)
2. Settlement reference: UETR {transaction.Uetr ?? "N/A"}, IMAD {transaction.Imad ?? "N/A"}, OMAD {transaction.Omad ?? "N/A"}
3. Amount: {transaction.AmountMinorUnits / 100.0m:N2} {transaction.Currency}
4. Receiving institution: {transaction.ReceiverBankCode}
5. {evidenceLine}

ALLEGATION:
Funds settled; posting withheld without justification.

The receiving institution has failed to:
- Confirm posting of settled funds within the applicable SLA
- Provide a valid attestation of posting status
- Make funds available and spendable to the beneficiary

This constitutes a potential violation of:
- Payment services regulations requiring timely crediting of funds
- Consumer protection requirements for fund availability
- Banking conduct standards for transparent communication

EVIDENCE:
This bundle contains comprehensive evidence including transaction timeline, settlement proof, bank acknowledgements (or lack thereof), missing ledger steps, posting attestation history, spendability test results, narrative lock history, and pattern correlation data.

REQUESTED ACTION:
Regulatory review and enforcement action as appropriate.

---
Generated by KoreNet Sentinel Ledger Finality Enforcement System
Bundle Reference: {transaction.KoreId}
Generated: {DateTime.UtcNow:O}
";
    }

    private async Task<string> BuildTransactionTimelineAsync(LedgerFinalityTransaction transaction)
    {
        var timeline = new List<object>();

        // Add all state transitions
        foreach (var transition in transaction.StateTransitions.OrderBy(t => t.TransitionedAt))
        {
            timeline.Add(new
            {
                Timestamp = transition.TransitionedAt,
                Event = "STATE_TRANSITION",
                FromState = transition.FromState.ToString(),
                ToState = transition.ToState.ToString(),
                EvidenceType = transition.EvidenceType,
                TriggerEvidence = transition.TriggerEvidence,
                WithinSla = transition.WithinSla,
                TransitionHash = transition.TransitionHash
            });
        }

        // Add posting attestation events
        foreach (var attestation in transaction.PostingAttestations.OrderBy(a => a.RequestedAt))
        {
            timeline.Add(new
            {
                Timestamp = attestation.RequestedAt,
                Event = "ATTESTATION_REQUESTED",
                BankCode = attestation.BankCode,
                SlaDeadline = attestation.SlaDeadline
            });

            if (attestation.RespondedAt.HasValue)
            {
                timeline.Add(new
                {
                    Timestamp = attestation.RespondedAt,
                    Event = "ATTESTATION_RESPONSE",
                    BankCode = attestation.BankCode,
                    Status = attestation.Status.ToString(),
                    Statement = attestation.Statement,
                    WithinSla = attestation.WithinSla
                });
            }
        }

        // Add violation events
        foreach (var violation in transaction.ViolationEvents.OrderBy(v => v.DetectedAt))
        {
            timeline.Add(new
            {
                Timestamp = violation.DetectedAt,
                Event = "VIOLATION_DETECTED",
                ViolationType = violation.ViolationType.ToString(),
                ViolationCode = violation.ViolationCode,
                Description = violation.Description,
                Severity = violation.Severity
            });
        }

        return JsonSerializer.Serialize(timeline.OrderBy(t => ((dynamic)t).Timestamp), new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildSettlementProof(LedgerFinalityTransaction transaction, PaymentTruthReporting.TruthReport truthReport)
    {
        return JsonSerializer.Serialize(new
        {
            TransactionId = transaction.Id,
            KoreId = transaction.KoreId,
            UETR = transaction.Uetr,
            IMAD = transaction.Imad,
            OMAD = transaction.Omad,
            SettledAt = transaction.SettledAt,
            Amount = transaction.AmountMinorUnits,
            Currency = transaction.Currency,
            SenderBank = transaction.SenderBankCode,
            ReceiverBank = transaction.ReceiverBankCode,
            Corridor = transaction.Corridor,
            RailType = transaction.RailType,
            StateChainHash = transaction.StateChainHash,
            // W6: canonical settlement-truth projection. Internal ledger
            // states (SETTLED/POSTED/AVAILABLE/SPENDABLE) are internal facts;
            // the evidence classes below are the only settlement-truth claims
            // this bundle makes. BeneficiaryCredit/EndToEndComplete can only
            // be true when authenticated evidence facts exist — they are
            // never minted by internal state.
            CanonicalEvidence = new
            {
                StoreAvailable = truthReport.StoreAvailable,
                CanonicalEvidenceClass = truthReport.CanonicalEvidenceClass,
                RecordedEvidenceClasses = truthReport.RecordedClasses,
                TransportAckVerified = truthReport.TransportAcknowledged,
                RailSettlementVerified = truthReport.RailSettled,
                DestinationPostingVerified = truthReport.DestinationPosted,
                BeneficiaryCreditVerified = truthReport.BeneficiaryCredited,
                EndToEndVerified = truthReport.EndToEndComplete,
                PartialOutcome = truthReport.PartialOutcome,
                Note = truthReport.StoreAvailable
                    ? "Evidence classes are recorded settlement facts. RailSettlement/DestinationPosting are internal settlement evidence only — never beneficiary credit."
                    : "Payment-truth store unavailable; settlement states are UNVERIFIED (fail-closed)."
            }
        }, new JsonSerializerOptions { WriteIndented = true });
    }

    private async Task<string> BuildBankAcknowledgementsAsync(LedgerFinalityTransaction transaction)
    {
        var acks = transaction.PostingAttestations.Select(a => new
        {
            AttestationId = a.Id,
            BankCode = a.BankCode,
            BankName = a.BankName,
            Status = a.Status.ToString(),
            Statement = a.Statement,
            RequestedAt = a.RequestedAt,
            RespondedAt = a.RespondedAt,
            SlaDeadline = a.SlaDeadline,
            WithinSla = a.WithinSla,
            ReminderCount = a.ReminderCount,
            HasTriggeredEscalation = a.HasTriggeredEscalation
        }).ToList();

        return JsonSerializer.Serialize(acks, new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildMissingLedgerStep(LedgerFinalityTransaction transaction)
    {
        var expectedStates = new[] { LedgerState.INITIATED, LedgerState.ACKNOWLEDGED, LedgerState.SETTLED, LedgerState.POSTED, LedgerState.AVAILABLE, LedgerState.SPENDABLE };
        var achievedStates = transaction.StateTransitions.Select(t => t.ToState).Distinct().ToHashSet();

        var missingSteps = expectedStates
            .Where(s => !achievedStates.Contains(s) && (int)s > (int)transaction.CurrentState)
            .Select(s => new
            {
                State = s.ToString(),
                Description = GetStateDescription(s),
                IsMissing = true
            }).ToList();

        return JsonSerializer.Serialize(new
        {
            CurrentState = transaction.CurrentState.ToString(),
            ExpectedState = GetNextExpectedState(transaction.CurrentState).ToString(),
            MissingSteps = missingSteps,
            HighlightedIssue = $"Transaction stuck at {transaction.CurrentState}. Expected progression to {GetNextExpectedState(transaction.CurrentState)}."
        }, new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildPostingAttestationHistory(LedgerFinalityTransaction transaction)
    {
        return JsonSerializer.Serialize(transaction.PostingAttestations.Select(a => new
        {
            Id = a.Id,
            BankCode = a.BankCode,
            Status = a.Status.ToString(),
            Statement = a.Statement,
            IssuerType = a.IssuerType,
            IssuerName = a.IssuerName,
            RequestedAt = a.RequestedAt,
            RespondedAt = a.RespondedAt,
            SlaDeadline = a.SlaDeadline,
            WithinSla = a.WithinSla,
            ReminderCount = a.ReminderCount,
            HasTriggeredEscalation = a.HasTriggeredEscalation,
            EscalationTriggeredAt = a.EscalationTriggeredAt
        }).ToList(), new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildSpendabilityTestResults(LedgerFinalityTransaction transaction)
    {
        return JsonSerializer.Serialize(transaction.SpendabilityTests.Select(t => new
        {
            Id = t.Id,
            TestType = t.TestType.ToString(),
            Result = t.Result.ToString(),
            TestAmount = t.TestAmountMinorUnits,
            TestCurrency = t.TestCurrency,
            InitiatedAt = t.InitiatedAt,
            CompletedAt = t.CompletedAt,
            FailureReason = t.FailureReason,
            FailureCode = t.FailureCode,
            HasTriggeredViolation = t.HasTriggeredViolation
        }).ToList(), new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildNarrativeLockHistory(LedgerFinalityTransaction transaction)
    {
        return JsonSerializer.Serialize(transaction.NarrativeLocks.OrderBy(n => n.SequenceNumber).Select(n => new
        {
            Id = n.Id,
            SequenceNumber = n.SequenceNumber,
            BankCode = n.BankCode,
            NarrativeText = n.NarrativeText,
            NarrativeHash = n.NarrativeHash,
            Status = n.Status.ToString(),
            IsFirstNarrative = n.IsFirstNarrative,
            PriorNarrativeHash = n.PriorNarrativeHash,
            DeltaExplanation = n.DeltaExplanation,
            DriftDetected = n.DriftDetected,
            DriftScore = n.DriftScore,
            CredibilityBreachTriggered = n.CredibilityBreachTriggered,
            NarrativeSource = n.NarrativeSource,
            ReceivedAt = n.ReceivedAt
        }).ToList(), new JsonSerializerOptions { WriteIndented = true });
    }

    private async Task<string> BuildPatternCorrelationAsync(LedgerFinalityTransaction transaction)
    {
        // Find patterns related to this bank
        var patterns = await _dbContext.LedgerFinalityPatternTrackers
            .Where(p => p.BankCode == transaction.ReceiverBankCode || p.Corridor == transaction.Corridor)
            .ToListAsync();

        return JsonSerializer.Serialize(patterns.Select(p => new
        {
            PatternCode = p.PatternCode,
            PatternType = p.PatternType.ToString(),
            Description = p.Description,
            BankCode = p.BankCode,
            Corridor = p.Corridor,
            OccurrenceCount = p.OccurrenceCount,
            AverageDelayMinutes = p.AverageDelayMinutes,
            ConfidenceScore = p.ConfidenceScore,
            RiskWeight = p.RiskWeight,
            FirstOccurrence = p.FirstOccurrenceAt,
            LastOccurrence = p.LastOccurrenceAt
        }).ToList(), new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildCanonicalJson(RegulatorBundle bundle)
    {
        return JsonSerializer.Serialize(new
        {
            BundleReference = bundle.BundleReference,
            GeneratedAt = DateTime.UtcNow,
            RegulatorCode = bundle.RegulatorCode,
            RegulatorName = bundle.RegulatorName,
            TargetBankCode = bundle.TargetBankCode,
            TargetBankName = bundle.TargetBankName,
            LegalFraming = bundle.LegalFraming,
            Sections = new
            {
                TransactionTimeline = bundle.TransactionTimelineJson,
                SettlementProof = bundle.SettlementProofJson,
                BankAcknowledgements = bundle.BankAcknowledgementsJson,
                MissingLedgerStep = bundle.MissingLedgerStepJson,
                PostingAttestationHistory = bundle.PostingAttestationHistoryJson,
                SpendabilityTestResults = bundle.SpendabilityTestResultsJson,
                NarrativeLockHistory = bundle.NarrativeLockHistoryJson,
                PatternCorrelation = bundle.PatternCorrelationJson
            }
        }, new JsonSerializerOptions { WriteIndented = true });
    }

    private byte[] GeneratePdf(RegulatorBundle bundle, LedgerFinalityTransaction transaction)
    {
        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(50);
                page.DefaultTextStyle(x => x.FontSize(10));

                page.Header().Element(ComposeHeader);
                page.Content().Element(c => ComposeContent(c, bundle, transaction));
                page.Footer().Element(ComposeFooter);
            });
        });

        return document.GeneratePdf();
    }

    private void ComposeHeader(IContainer container)
    {
        container.Row(row =>
        {
            row.RelativeItem().Column(column =>
            {
                column.Item().Text("REGULATOR EVENT BUNDLE").Bold().FontSize(16);
                column.Item().Text("KoreNet Sentinel Ledger Finality Enforcement System").FontSize(10);
                column.Item().Text($"Generated: {DateTime.UtcNow:O}").FontSize(8);
            });
        });
    }

    private void ComposeContent(IContainer container, RegulatorBundle bundle, LedgerFinalityTransaction transaction)
    {
        container.PaddingVertical(20).Column(column =>
        {
            // Bundle Reference
            column.Item().Text($"Bundle Reference: {bundle.BundleReference}").Bold();
            column.Item().Text($"Target Regulator: {bundle.RegulatorName} ({bundle.RegulatorCode})");
            column.Item().Text($"Target Bank: {bundle.TargetBankName} ({bundle.TargetBankCode})");
            column.Item().PaddingVertical(10).LineHorizontal(1);

            // Legal Framing
            column.Item().Text("LEGAL FRAMING").Bold().FontSize(12);
            column.Item().Text(bundle.LegalFraming).FontSize(9);
            column.Item().PaddingVertical(10).LineHorizontal(1);

            // Transaction Summary
            column.Item().Text("TRANSACTION SUMMARY").Bold().FontSize(12);
            column.Item().Text($"KoreID: {transaction.KoreId}");
            column.Item().Text($"Amount: {transaction.AmountMinorUnits / 100.0m:N2} {transaction.Currency}");
            column.Item().Text($"UETR: {transaction.Uetr ?? "N/A"}");
            column.Item().Text($"Current State: {transaction.CurrentState}");
            column.Item().Text($"Settlement Date: {transaction.SettledAt:O}");
            column.Item().Text($"Violation: {transaction.ViolationType?.ToString() ?? "N/A"}");
            column.Item().PaddingVertical(10).LineHorizontal(1);

            // Bundle Hash
            column.Item().Text("INTEGRITY VERIFICATION").Bold().FontSize(12);
            column.Item().Text($"Bundle Hash: {bundle.BundleHash}").FontSize(8);
            column.Item().Text($"LICK Signature: {bundle.LickSignature}").FontSize(8);
        });
    }

    private void ComposeFooter(IContainer container)
    {
        container.AlignCenter().Text(text =>
        {
            text.Span("Page ");
            text.CurrentPageNumber();
            text.Span(" of ");
            text.TotalPages();
            text.Span(" | KoreNet Sentinel | CONFIDENTIAL");
        });
    }

    private string GetStateDescription(LedgerState state)
    {
        return state switch
        {
            LedgerState.INITIATED => "Transaction initiated",
            LedgerState.ACKNOWLEDGED => "Transaction acknowledged by receiving institution",
            // W6: state descriptions are qualified — internal ledger states are
            // internal facts, never beneficiary credit or end-to-end completion.
            LedgerState.SETTLED => "Internal ledger state: settlement recorded (rail-settlement evidence class at most)",
            LedgerState.POSTED => "Internal ledger state: posting recorded (destination-posting evidence class at most; not beneficiary credit)",
            LedgerState.AVAILABLE => "Internal ledger state: funds marked available",
            LedgerState.SPENDABLE => "Internal ledger state: funds marked spendable",
            _ => state.ToString()
        };
    }

    private LedgerState GetNextExpectedState(LedgerState currentState)
    {
        return currentState switch
        {
            LedgerState.INITIATED => LedgerState.ACKNOWLEDGED,
            LedgerState.ACKNOWLEDGED => LedgerState.SETTLED,
            LedgerState.SETTLED => LedgerState.POSTED,
            LedgerState.POSTED => LedgerState.AVAILABLE,
            LedgerState.AVAILABLE => LedgerState.SPENDABLE,
            _ => currentState
        };
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

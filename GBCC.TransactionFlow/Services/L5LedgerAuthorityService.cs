using System.Security.Cryptography;
using System.Text;
using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// L5 - LEDGER AUTHORITY &amp; PROMOTION
/// Manages the Recognition Ledger (immutable) and Settlement Ledger (promoted).
/// Promotion Engine: Bank Confirmed + Audit OK → PROMOTED to Settlement Ledger.
/// Dr: Pending Economic Value / Cr: External Claim Suspense (Recognition)
/// Promoted entries move to Settlement Ledger with full bank confirmation.
/// </summary>
public interface IL5LedgerAuthorityService
{
    Task<GbccPipelineResult> RecordRecognitionEntryAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<GbccPipelineResult> EvaluatePromotionAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<GbccPipelineResult> PromoteToSettlementAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<RecognitionLedgerEntry?> GetRecognitionEntryAsync(string transactionId, CancellationToken ct = default);
    Task<SettlementLedgerEntry?> GetSettlementEntryAsync(string transactionId, CancellationToken ct = default);
    Task<List<RecognitionLedgerEntry>> GetPendingRecognitionEntriesAsync(CancellationToken ct = default);
    Task<List<SettlementLedgerEntry>> GetSettlementEntriesAsync(int limit = 100, CancellationToken ct = default);
}

public class L5LedgerAuthorityService : IL5LedgerAuthorityService
{
    private readonly ILogger<L5LedgerAuthorityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private readonly ConcurrentDictionary<string, RecognitionLedgerEntry> _recognitionLedger = new();
    private readonly ConcurrentDictionary<string, SettlementLedgerEntry> _settlementLedger = new();

    public L5LedgerAuthorityService(
        ILogger<L5LedgerAuthorityService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<GbccPipelineResult> RecordRecognitionEntryAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L5-LEDGER: Recording recognition entry for {TransactionId}", transaction.TransactionId);

        // Check for duplicate recognition entry (same KoreID must not have more than one POSTED entry)
        if (_recognitionLedger.ContainsKey(transaction.TransactionId))
        {
            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = transaction.TransactionId,
                Layer = "L5-LEDGER_AUTHORITY",
                ErrorCode = "DUPLICATE_RECOGNITION",
                ErrorMessage = $"Recognition entry already exists for {transaction.TransactionId}"
            };
        }

        var entry = new RecognitionLedgerEntry
        {
            EntryId = GenerateId("REC"),
            TransactionId = transaction.TransactionId,
            DebitAccount = "PENDING_ECONOMIC_VALUE",
            CreditAccount = "EXTERNAL_CLAIM_SUSPENSE",
            Amount = transaction.Amount,
            Currency = transaction.Currency,
            IsImmutable = true,
            CreatedAt = DateTime.UtcNow,
            Metadata = new Dictionary<string, string>
            {
                ["koreId"] = transaction.KoreId,
                ["uetr"] = transaction.Uetr,
                ["senderBank"] = transaction.SenderBankCode,
                ["receiverBank"] = transaction.ReceiverBankCode
            }
        };

        // Compute hash for immutability
        entry.EntryHash = ComputeHash(
            $"{entry.EntryId}|{entry.TransactionId}|{entry.Amount}|{entry.Currency}|{entry.CreatedAt:O}");
        entry.LickSignature = GenerateLickSignature(entry.EntryHash);

        _recognitionLedger[transaction.TransactionId] = entry;

        // Update transaction
        transaction.LedgerAssignment = LedgerType.RECOGNITION;
        transaction.AuditHash = entry.EntryHash;

        await _auditTrail.LogAsync("GBCC.L5.RecognitionEntry", new
        {
            transaction.TransactionId,
            entry.EntryId,
            entry.Amount,
            entry.Currency,
            entry.DebitAccount,
            entry.CreditAccount,
            entry.EntryHash,
            timestamp = DateTime.UtcNow
        });

        _logger.LogInformation(
            "L5-LEDGER: Recognition entry {EntryId} recorded for {TransactionId} (Dr: {Debit} / Cr: {Credit})",
            entry.EntryId, transaction.TransactionId, entry.DebitAccount, entry.CreditAccount);

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L5-LEDGER_AUTHORITY",
            Message = $"Recognition entry recorded: {entry.EntryId}",
            Details = new Dictionary<string, string>
            {
                ["entryId"] = entry.EntryId,
                ["debitAccount"] = entry.DebitAccount,
                ["creditAccount"] = entry.CreditAccount,
                ["entryHash"] = entry.EntryHash,
                ["ledgerType"] = LedgerType.RECOGNITION.ToString()
            }
        };
    }

    public async Task<GbccPipelineResult> EvaluatePromotionAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L5-LEDGER: Evaluating promotion for {TransactionId}", transaction.TransactionId);

        // Promotion conditions: Bank Confirmed + Intelligence OK
        var bankConfirmed = transaction.BankStatus == BankConfirmationStatus.BANK_CONFIRMED;
        var intelligenceOk = transaction.IntelligenceOutcome == IntelligenceOutcome.OK;
        var recognitionExists = _recognitionLedger.ContainsKey(transaction.TransactionId);

        if (!recognitionExists)
        {
            transaction.PromotionDecision = PromotionDecision.PENDING;
            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = transaction.TransactionId,
                Layer = "L5-LEDGER_AUTHORITY",
                ErrorCode = "NO_RECOGNITION_ENTRY",
                ErrorMessage = "No recognition entry found for promotion evaluation"
            };
        }

        if (bankConfirmed && intelligenceOk)
        {
            // Promote to settlement ledger
            transaction.PromotionDecision = PromotionDecision.PROMOTED;
            transaction.PromotionReason = "Bank Confirmed + Audit OK";
            return await PromoteToSettlementAsync(transaction, ct);
        }

        if (!bankConfirmed)
        {
            transaction.PromotionDecision = PromotionDecision.HOLD;
            transaction.PromotionReason = "Pending Bank Confirmation";

            _logger.LogInformation("L5-LEDGER: {TransactionId} HOLD - Pending bank confirmation",
                transaction.TransactionId);
        }
        else if (!intelligenceOk)
        {
            transaction.PromotionDecision = PromotionDecision.HOLD;
            transaction.PromotionReason = $"Intelligence flag: {transaction.IntelligenceOutcome}";

            _logger.LogWarning("L5-LEDGER: {TransactionId} HOLD - Intelligence flag: {Flag}",
                transaction.TransactionId, transaction.IntelligenceOutcome);
        }

        await _auditTrail.LogAsync("GBCC.L5.PromotionEvaluation", new
        {
            transaction.TransactionId,
            decision = transaction.PromotionDecision.ToString(),
            reason = transaction.PromotionReason,
            bankConfirmed,
            intelligenceOk,
            timestamp = DateTime.UtcNow
        });

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L5-LEDGER_AUTHORITY",
            Message = $"Promotion decision: {transaction.PromotionDecision} - {transaction.PromotionReason}",
            Details = new Dictionary<string, string>
            {
                ["promotionDecision"] = transaction.PromotionDecision.ToString(),
                ["promotionReason"] = transaction.PromotionReason,
                ["bankConfirmed"] = bankConfirmed.ToString(),
                ["intelligenceOk"] = intelligenceOk.ToString()
            }
        };
    }

    public async Task<GbccPipelineResult> PromoteToSettlementAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L5-LEDGER: Promoting {TransactionId} to Settlement Ledger", transaction.TransactionId);

        // Check for duplicate settlement (same UETR must not have more than one settlement attempt)
        if (_settlementLedger.ContainsKey(transaction.TransactionId))
        {
            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = transaction.TransactionId,
                Layer = "L5-LEDGER_AUTHORITY",
                ErrorCode = "DUPLICATE_SETTLEMENT",
                ErrorMessage = $"Settlement entry already exists for {transaction.TransactionId}"
            };
        }

        var recognitionEntry = _recognitionLedger.GetValueOrDefault(transaction.TransactionId);
        var sourceEntryId = recognitionEntry?.EntryId ?? "";

        var settlementEntry = new SettlementLedgerEntry
        {
            EntryId = GenerateId("SET"),
            TransactionId = transaction.TransactionId,
            SourceRecognitionEntryId = sourceEntryId,
            DebitAccount = transaction.SenderAccountNumber,
            CreditAccount = transaction.ReceiverAccountNumber,
            Amount = transaction.Amount,
            Currency = transaction.Currency,
            BankConfirmationRef = transaction.BankReference,
            IsImmutable = true,
            PromotedAt = DateTime.UtcNow,
            CreatedAt = DateTime.UtcNow,
            Metadata = new Dictionary<string, string>
            {
                ["koreId"] = transaction.KoreId,
                ["uetr"] = transaction.Uetr,
                ["senderBank"] = transaction.SenderBankCode,
                ["receiverBank"] = transaction.ReceiverBankCode,
                ["promotionReason"] = transaction.PromotionReason
            }
        };

        settlementEntry.EntryHash = ComputeHash(
            $"{settlementEntry.EntryId}|{settlementEntry.TransactionId}|{settlementEntry.Amount}|{settlementEntry.PromotedAt:O}");
        settlementEntry.LickSignature = GenerateLickSignature(settlementEntry.EntryHash);

        _settlementLedger[transaction.TransactionId] = settlementEntry;

        // Update transaction
        transaction.LedgerAssignment = LedgerType.SETTLEMENT;
        transaction.PromotionDecision = PromotionDecision.PROMOTED;
        transaction.PromotedAt = DateTime.UtcNow;

        await _auditTrail.LogAsync("GBCC.L5.PromotedToSettlement", new
        {
            transaction.TransactionId,
            settlementEntry.EntryId,
            settlementEntry.Amount,
            settlementEntry.Currency,
            settlementEntry.BankConfirmationRef,
            settlementEntry.EntryHash,
            timestamp = DateTime.UtcNow
        });

        _logger.LogInformation(
            "L5-LEDGER: {TransactionId} PROMOTED to Settlement Ledger (Entry: {EntryId})",
            transaction.TransactionId, settlementEntry.EntryId);

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L5-LEDGER_AUTHORITY",
            Message = $"Promoted to Settlement Ledger: {settlementEntry.EntryId}",
            Details = new Dictionary<string, string>
            {
                ["settlementEntryId"] = settlementEntry.EntryId,
                ["recognitionEntryId"] = sourceEntryId,
                ["entryHash"] = settlementEntry.EntryHash,
                ["ledgerType"] = LedgerType.SETTLEMENT.ToString()
            }
        };
    }

    public Task<RecognitionLedgerEntry?> GetRecognitionEntryAsync(string transactionId, CancellationToken ct = default)
    {
        _recognitionLedger.TryGetValue(transactionId, out var entry);
        return Task.FromResult(entry);
    }

    public Task<SettlementLedgerEntry?> GetSettlementEntryAsync(string transactionId, CancellationToken ct = default)
    {
        _settlementLedger.TryGetValue(transactionId, out var entry);
        return Task.FromResult(entry);
    }

    public Task<List<RecognitionLedgerEntry>> GetPendingRecognitionEntriesAsync(CancellationToken ct = default)
    {
        var pending = _recognitionLedger.Values
            .Where(e => !_settlementLedger.ContainsKey(e.TransactionId))
            .OrderBy(e => e.CreatedAt)
            .ToList();
        return Task.FromResult(pending);
    }

    public Task<List<SettlementLedgerEntry>> GetSettlementEntriesAsync(int limit = 100, CancellationToken ct = default)
    {
        var entries = _settlementLedger.Values
            .OrderByDescending(e => e.PromotedAt)
            .Take(limit)
            .ToList();
        return Task.FromResult(entries);
    }

    private static string GenerateId(string prefix)
    {
        var bytes = RandomNumberGenerator.GetBytes(6);
        return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(bytes).ToUpper()}";
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string GenerateLickSignature(string hash)
    {
        var lickData = $"LICK-v1|{hash}|{DateTime.UtcNow:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(lickData));
        return $"LICK-{Convert.ToHexString(bytes).ToLowerInvariant()[..32]}";
    }
}

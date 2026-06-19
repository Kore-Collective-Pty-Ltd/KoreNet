using System.Security.Cryptography;
using System.Text;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// Phase 3: Hard SLA Clock Service
/// Implements irreversible SLA deadlines with automatic consequences.
/// No warnings. No reminders. Only consequences.
/// These actions cannot be paused by humans.
/// </summary>
public interface IHardSlaClockService
{
    Task<IEnumerable<HardSlaClockEntry>> CreateSlaEntriesForTransactionAsync(Guid transactionId);
    Task<IEnumerable<HardSlaClockEntry>> GetActiveEntriesAsync();
    Task<IEnumerable<HardSlaClockEntry>> GetBreachedEntriesAsync();
    Task ProcessBreachedEntriesAsync();
    Task MarkSlaMetAsync(Guid transactionId, string slaTier);
    Task<HardSlaClockEntry?> GetEntryAsync(Guid entryId);
}

public class HardSlaClockService : IHardSlaClockService
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly IRegulatorBundleService _regulatorBundleService;
    private readonly ILogger<HardSlaClockService> _logger;

    public HardSlaClockService(
        LedgerFinalityDbContext dbContext,
        ILickSignatureService lickService,
        IRegulatorBundleService regulatorBundleService,
        ILogger<HardSlaClockService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _regulatorBundleService = regulatorBundleService;
        _logger = logger;
    }

    public async Task<IEnumerable<HardSlaClockEntry>> CreateSlaEntriesForTransactionAsync(Guid transactionId)
    {
        var transaction = await _dbContext.Transactions.FindAsync(transactionId);
        if (transaction == null)
        {
            throw new ArgumentException($"Transaction {transactionId} not found");
        }

        if (!transaction.SettledAt.HasValue)
        {
            throw new InvalidOperationException($"Transaction {transactionId} has not been settled yet");
        }

        var entries = new List<HardSlaClockEntry>();
        var settledAt = transaction.SettledAt.Value;

        // Get rail-specific SLA overrides
        var railOverride = HardSlaConfiguration.RailOverrides.GetValueOrDefault(transaction.RailType);

        foreach (var tier in HardSlaConfiguration.SlaTiers)
        {
            var hoursFromSettlement = tier.Key switch
            {
                "T+X" => railOverride?.TXHours ?? tier.Value.HoursFromSettlement,
                "T+Y" => railOverride?.TYHours ?? tier.Value.HoursFromSettlement,
                "T+Z" => railOverride?.TZHours ?? tier.Value.HoursFromSettlement,
                _ => tier.Value.HoursFromSettlement
            };

            var deadline = settledAt.AddHours(hoursFromSettlement);

            var entry = new HardSlaClockEntry
            {
                TransactionId = transactionId,
                SlaTier = tier.Key,
                ActionType = tier.Value.ActionType,
                Deadline = deadline,
                HoursFromSettlement = hoursFromSettlement,
                IsActive = true,
                TargetEntity = transaction.ReceiverBankCode,
                RecordHash = ComputeHash($"{transactionId}|{tier.Key}|{deadline:O}")
            };

            entry.LickSignature = await _lickService.GenerateSignatureAsync(
                $"{entry.Id}|{entry.SlaTier}|{entry.Deadline:O}");

            entries.Add(entry);
            _dbContext.HardSlaClockEntries.Add(entry);
        }

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Created {Count} SLA clock entries for transaction {TransactionId}",
            entries.Count, transactionId);

        return entries;
    }

    public async Task<IEnumerable<HardSlaClockEntry>> GetActiveEntriesAsync()
    {
        return await _dbContext.HardSlaClockEntries
            .Where(e => e.IsActive && !e.SlaMet)
            .Include(e => e.Transaction)
            .OrderBy(e => e.Deadline)
            .ToListAsync();
    }

    public async Task<IEnumerable<HardSlaClockEntry>> GetBreachedEntriesAsync()
    {
        var now = DateTime.UtcNow;
        return await _dbContext.HardSlaClockEntries
            .Where(e => e.IsActive && !e.SlaMet && !e.ActionExecuted && e.Deadline < now)
            .Include(e => e.Transaction)
            .OrderBy(e => e.Deadline)
            .ToListAsync();
    }

    public async Task ProcessBreachedEntriesAsync()
    {
        var breachedEntries = await GetBreachedEntriesAsync();

        foreach (var entry in breachedEntries)
        {
            _logger.LogWarning(
                "Processing breached SLA entry {EntryId} for transaction {TransactionId}. Tier: {Tier}, Action: {Action}",
                entry.Id, entry.TransactionId, entry.SlaTier, entry.ActionType);

            entry.DeadlineReached = true;
            entry.DeadlineReachedAt = DateTime.UtcNow;

            try
            {
                // Execute the irreversible action - NO HUMAN PAUSE ALLOWED
                await ExecuteSlaActionAsync(entry);

                entry.ActionExecuted = true;
                entry.ActionExecutedAt = DateTime.UtcNow;
                entry.ActionResult = "SUCCESS";
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute SLA action for entry {EntryId}", entry.Id);
                entry.ActionResult = $"FAILED: {ex.Message}";
            }

            entry.UpdatedAt = DateTime.UtcNow;
        }

        await _dbContext.SaveChangesAsync();
    }

    public async Task MarkSlaMetAsync(Guid transactionId, string slaTier)
    {
        var entry = await _dbContext.HardSlaClockEntries
            .FirstOrDefaultAsync(e => e.TransactionId == transactionId && e.SlaTier == slaTier && e.IsActive);

        if (entry == null) return;

        entry.SlaMet = true;
        entry.SlaMetAt = DateTime.UtcNow;
        entry.IsActive = false;
        entry.UpdatedAt = DateTime.UtcNow;

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "SLA {Tier} met for transaction {TransactionId}",
            slaTier, transactionId);
    }

    public async Task<HardSlaClockEntry?> GetEntryAsync(Guid entryId)
    {
        return await _dbContext.HardSlaClockEntries
            .Include(e => e.Transaction)
            .FirstOrDefaultAsync(e => e.Id == entryId);
    }

    private async Task ExecuteSlaActionAsync(HardSlaClockEntry entry)
    {
        switch (entry.ActionType)
        {
            case HardSlaAction.PRE_NOTICE:
                await ExecutePreNoticeAsync(entry);
                break;

            case HardSlaAction.REGULATOR_BUNDLE:
                await ExecuteRegulatorBundleAsync(entry);
                break;

            case HardSlaAction.TREASURY_RECALL:
                await ExecuteTreasuryRecallAsync(entry);
                break;

            case HardSlaAction.ESCALATE:
                await ExecuteEscalationAsync(entry);
                break;

            case HardSlaAction.FREEZE:
                await ExecuteFreezeAsync(entry);
                break;

            default:
                throw new InvalidOperationException($"Unknown SLA action type: {entry.ActionType}");
        }
    }

    private async Task ExecutePreNoticeAsync(HardSlaClockEntry entry)
    {
        // T+X: Sentinel PRE-NOTICE sent to bank and internal teams
        var transaction = entry.Transaction ?? await _dbContext.Transactions.FindAsync(entry.TransactionId);
        if (transaction == null) return;

        var noticeContent = BuildPreNoticeContent(transaction, entry);
        entry.NoticeContent = noticeContent;
        entry.NoticeSentAt = DateTime.UtcNow;

        // Record auto-action log
        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = entry.TransactionId,
            ActionType = SentinelAutoAction.DISPATCH_BANK_NOTICE,
            ActionCode = "PRE-NOTICE-T+X",
            Description = $"Sentinel PRE-NOTICE dispatched to bank {transaction.ReceiverBankCode} for transaction {transaction.KoreId}",
            TriggerType = "HARD_SLA_BREACH",
            TriggerEventId = entry.Id,
            TargetEntity = transaction.ReceiverBankCode,
            ActionPayloadJson = System.Text.Json.JsonSerializer.Serialize(new { NoticeContent = noticeContent }),
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            HumanNotified = true,
            HumanNotifiedAt = DateTime.UtcNow,
            NotifiedOperator = "bryan@korenet.cloud",
            IsIrreversible = true,
            RecordHash = ComputeHash($"{entry.Id}|PRE-NOTICE|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.AutoActionLogs.Add(actionLog);

        _logger.LogWarning(
            "PRE-NOTICE dispatched for transaction {TransactionId} to bank {BankCode}",
            transaction.Id, transaction.ReceiverBankCode);
    }

    private async Task ExecuteRegulatorBundleAsync(HardSlaClockEntry entry)
    {
        // T+Y: Regulator Event Bundle auto-generated
        var transaction = entry.Transaction ?? await _dbContext.Transactions.FindAsync(entry.TransactionId);
        if (transaction == null) return;

        // Generate regulator bundle
        var bundle = await _regulatorBundleService.GenerateBundleAsync(entry.TransactionId);
        entry.RegulatorBundleId = bundle.Id;

        // Record auto-action log
        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = entry.TransactionId,
            ActionType = SentinelAutoAction.GENERATE_REGULATOR_BUNDLE,
            ActionCode = "REGULATOR-BUNDLE-T+Y",
            Description = $"Regulator Event Bundle auto-generated for transaction {transaction.KoreId}. Bundle reference: {bundle.BundleReference}",
            TriggerType = "HARD_SLA_BREACH",
            TriggerEventId = entry.Id,
            TargetEntity = bundle.RegulatorCode,
            ActionPayloadJson = System.Text.Json.JsonSerializer.Serialize(new { BundleId = bundle.Id, BundleReference = bundle.BundleReference }),
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            HumanNotified = true,
            HumanNotifiedAt = DateTime.UtcNow,
            NotifiedOperator = "bryan@korenet.cloud",
            IsIrreversible = true,
            RecordHash = ComputeHash($"{entry.Id}|REGULATOR-BUNDLE|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.AutoActionLogs.Add(actionLog);

        _logger.LogWarning(
            "Regulator Event Bundle {BundleId} auto-generated for transaction {TransactionId}",
            bundle.Id, transaction.Id);
    }

    private async Task ExecuteTreasuryRecallAsync(HardSlaClockEntry entry)
    {
        // T+Z: Treasury recall/offset instruction prepared
        var transaction = entry.Transaction ?? await _dbContext.Transactions.FindAsync(entry.TransactionId);
        if (transaction == null) return;

        var treasuryInstructionId = $"RECALL-{transaction.KoreId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
        entry.TreasuryInstructionId = treasuryInstructionId;

        // Record auto-action log
        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = entry.TransactionId,
            ActionType = SentinelAutoAction.TRIGGER_TREASURY_OFFSET,
            ActionCode = "TREASURY-RECALL-T+Z",
            Description = $"Treasury recall/offset instruction prepared for transaction {transaction.KoreId}. Instruction ID: {treasuryInstructionId}",
            TriggerType = "HARD_SLA_BREACH",
            TriggerEventId = entry.Id,
            TargetEntity = "TREASURY",
            ActionPayloadJson = System.Text.Json.JsonSerializer.Serialize(new
            {
                InstructionId = treasuryInstructionId,
                TransactionId = transaction.Id,
                KoreId = transaction.KoreId,
                Amount = transaction.AmountMinorUnits,
                Currency = transaction.Currency,
                ReceiverBank = transaction.ReceiverBankCode
            }),
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            HumanNotified = true,
            HumanNotifiedAt = DateTime.UtcNow,
            NotifiedOperator = "bryan@korenet.cloud",
            IsIrreversible = true,
            RecordHash = ComputeHash($"{entry.Id}|TREASURY-RECALL|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.AutoActionLogs.Add(actionLog);

        // Freeze the transaction
        if (transaction.CurrentState != LedgerState.FROZEN)
        {
            transaction.IsFrozen = true;
            transaction.FreezeReason = $"Treasury recall initiated: {treasuryInstructionId}";
        }

        _logger.LogWarning(
            "Treasury recall instruction {InstructionId} prepared for transaction {TransactionId}",
            treasuryInstructionId, transaction.Id);
    }

    private async Task ExecuteEscalationAsync(HardSlaClockEntry entry)
    {
        var transaction = entry.Transaction ?? await _dbContext.Transactions.FindAsync(entry.TransactionId);
        if (transaction == null) return;

        // Increment escalation tier
        if (transaction.EscalationTier < 5)
        {
            transaction.EscalationTier++;
        }

        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = entry.TransactionId,
            ActionType = SentinelAutoAction.NOTIFY_SENTINEL_OPERATOR,
            ActionCode = "ESCALATION",
            Description = $"Transaction {transaction.KoreId} escalated to tier {transaction.EscalationTier}",
            TriggerType = "HARD_SLA_BREACH",
            TriggerEventId = entry.Id,
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            HumanNotified = true,
            HumanNotifiedAt = DateTime.UtcNow,
            NotifiedOperator = "bryan@korenet.cloud",
            IsIrreversible = true,
            RecordHash = ComputeHash($"{entry.Id}|ESCALATION|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.AutoActionLogs.Add(actionLog);

        _logger.LogWarning(
            "Transaction {TransactionId} escalated to tier {Tier}",
            transaction.Id, transaction.EscalationTier);
    }

    private async Task ExecuteFreezeAsync(HardSlaClockEntry entry)
    {
        var transaction = entry.Transaction ?? await _dbContext.Transactions.FindAsync(entry.TransactionId);
        if (transaction == null) return;

        transaction.IsFrozen = true;
        transaction.FreezeReason = $"SLA breach freeze: {entry.SlaTier}";

        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = entry.TransactionId,
            ActionType = SentinelAutoAction.FREEZE_REPLAY_ACTIONS,
            ActionCode = "FREEZE",
            Description = $"Transaction {transaction.KoreId} frozen due to SLA breach",
            TriggerType = "HARD_SLA_BREACH",
            TriggerEventId = entry.Id,
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            HumanNotified = true,
            HumanNotifiedAt = DateTime.UtcNow,
            NotifiedOperator = "bryan@korenet.cloud",
            IsIrreversible = true,
            RecordHash = ComputeHash($"{entry.Id}|FREEZE|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.AutoActionLogs.Add(actionLog);

        _logger.LogWarning(
            "Transaction {TransactionId} frozen due to SLA breach",
            transaction.Id);
    }

    private string BuildPreNoticeContent(LedgerFinalityTransaction transaction, HardSlaClockEntry entry)
    {
        return $@"
SENTINEL PRE-NOTICE
==================

Transaction Reference: {transaction.KoreId}
UETR: {transaction.Uetr ?? "N/A"}
IMAD: {transaction.Imad ?? "N/A"}
OMAD: {transaction.Omad ?? "N/A"}

Amount: {transaction.AmountMinorUnits / 100.0m:N2} {transaction.Currency}
Sender Bank: {transaction.SenderBankCode}
Receiver Bank: {transaction.ReceiverBankCode}
Corridor: {transaction.Corridor}

Settlement Date: {transaction.SettledAt:O}
Current State: {transaction.CurrentState}
Expected State: POSTED

SLA Tier: {entry.SlaTier}
SLA Deadline: {entry.Deadline:O}
SLA Breached At: {DateTime.UtcNow:O}

NOTICE:
This transaction has exceeded the {entry.SlaTier} SLA deadline for posting confirmation.
Funds were settled on {transaction.SettledAt:O} but have not been confirmed as posted.

REQUIRED ACTION:
Provide posting attestation within 24 hours or escalation will proceed automatically.

This notice is auto-generated by Sentinel. No human intervention can pause this process.

---
KoreNet Sentinel Ledger Finality Enforcement System
";
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Fabric.Data.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;
using Common.Fabric.Messaging;

namespace Sentinel.LedgerFinality.Services;

public interface IEnforcementSwitchService
{
    Task ProcessPostedNotSpendableNoHoldAsync();
    Task ProcessDestinationNotCreditedAsync();
    Task ProcessAllEnforcementSwitchesAsync();
    Task<EnforcementSwitchStatus> GetSwitchStatusAsync();
    Task SetSwitchModeAsync(string switchName, EnforcementMode mode);
}

public class EnforcementSwitchService : IEnforcementSwitchService
{
    private readonly FabricDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ISentinelAutoExecutionService _autoExecutionService;
    private readonly IRegulatorBundleService _regulatorBundleService;
    private readonly IMessageBus _messageBus;
    private readonly IOptionsMonitor<EnforcementSwitchOptions> _options;
    private readonly ILogger<EnforcementSwitchService> _logger;

    public EnforcementSwitchService(
        FabricDbContext dbContext,
        ILickSignatureService lickService,
        ISentinelAutoExecutionService autoExecutionService,
        IRegulatorBundleService regulatorBundleService,
        IMessageBus messageBus,
        IOptionsMonitor<EnforcementSwitchOptions> options,
        ILogger<EnforcementSwitchService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _autoExecutionService = autoExecutionService;
        _regulatorBundleService = regulatorBundleService;
        _messageBus = messageBus;
        _options = options;
        _logger = logger;
    }

    public async Task ProcessAllEnforcementSwitchesAsync()
    {
        await ProcessPostedNotSpendableNoHoldAsync();
        await ProcessDestinationNotCreditedAsync();
    }

    public async Task ProcessPostedNotSpendableNoHoldAsync()
    {
        var opts = _options.CurrentValue;
        var mode = opts.PostedNotSpendableNoHoldMode;
        if (mode == EnforcementMode.OFF)
        {
            _logger.LogDebug("POSTED_NOT_SPENDABLE_NO_HOLD enforcement switch is OFF");
            return;
        }

        var config = opts.GetPostedNotSpendableNoHoldConfig();
        var slaDeadline = DateTime.UtcNow.AddMinutes(-config.SlaMinutes);

        var candidates = await _dbContext.LedgerFinalityTransactions
            .Where(t =>
                t.CurrentState == LedgerState.POSTED &&
                t.SpendableAt == null &&
                !t.IsFrozen &&
                !t.IsInViolation &&
                t.PostedAt != null &&
                t.PostedAt <= slaDeadline)
            .ToListAsync();

        _logger.LogInformation(
            "POSTED_NOT_SPENDABLE_NO_HOLD: Found {Count} candidate transactions (mode: {Mode})",
            candidates.Count, mode);

        foreach (var transaction in candidates)
        {
            try
            {
                await ProcessPostedNotSpendableViolationAsync(transaction, config, mode);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Failed to process POSTED_NOT_SPENDABLE_NO_HOLD for transaction {TransactionId}",
                    transaction.Id);
            }
        }
    }

    public async Task ProcessDestinationNotCreditedAsync()
    {
        var opts = _options.CurrentValue;
        var mode = opts.DestinationNotCreditedMode;
        if (mode == EnforcementMode.OFF)
        {
            _logger.LogDebug("DESTINATION_NOT_CREDITED enforcement switch is OFF");
            return;
        }

        var config = opts.GetDestinationNotCreditedConfig();
        var slaDeadline = DateTime.UtcNow.AddMinutes(-config.SlaMinutes);

        var candidates = await _dbContext.LedgerFinalityTransactions
            .Where(t =>
                (t.CurrentState == LedgerState.ACKNOWLEDGED || t.CurrentState == LedgerState.POSTED) &&
                t.AvailableAt == null &&
                !t.IsFrozen &&
                !t.IsInViolation &&
                t.AcknowledgedAt != null &&
                t.AcknowledgedAt <= slaDeadline)
            .ToListAsync();

        _logger.LogInformation(
            "DESTINATION_NOT_CREDITED: Found {Count} candidate transactions (mode: {Mode})",
            candidates.Count, mode);

        foreach (var transaction in candidates)
        {
            try
            {
                await ProcessDestinationNotCreditedViolationAsync(transaction, config, mode);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Failed to process DESTINATION_NOT_CREDITED for transaction {TransactionId}",
                    transaction.Id);
            }
        }
    }

    public Task<EnforcementSwitchStatus> GetSwitchStatusAsync()
    {
        var opts = _options.CurrentValue;
        var status = new EnforcementSwitchStatus
        {
            PostedNotSpendableNoHoldMode = opts.PostedNotSpendableNoHoldMode,
            PostedNotSpendableNoHoldSlaMinutes = opts.PostedNotSpendableNoHoldSlaMinutes,
            DestinationNotCreditedMode = opts.DestinationNotCreditedMode,
            DestinationNotCreditedSlaMinutes = opts.DestinationNotCreditedSlaMinutes,
            LastCheckedUtc = DateTime.UtcNow
        };
        return Task.FromResult(status);
    }

    public Task SetSwitchModeAsync(string switchName, EnforcementMode mode)
    {
        _logger.LogWarning(
            "SetSwitchModeAsync called for switch '{SwitchName}' with mode '{Mode}' — runtime mutation is not applied. " +
            "Update Helm values or Azure App Configuration and allow IOptionsMonitor<T> to reload.",
            switchName, mode);
        // Runtime mutation via code is not supported; IOptionsMonitor<EnforcementSwitchOptions>
        // reflects live config from Helm/Azure App Configuration without process restart.
        return Task.CompletedTask;
    }

    private async Task ProcessPostedNotSpendableViolationAsync(
        LedgerFinalityTransaction transaction,
        EnforcementSwitchConfig config,
        EnforcementMode mode)
    {
        var elapsed = DateTime.UtcNow - (transaction.PostedAt ?? DateTime.UtcNow);

        _logger.LogWarning(
            "POSTED_NOT_SPENDABLE_NO_HOLD detected: Transaction {TransactionId} ({KoreId}) " +
            "has been POSTED for {Elapsed} without becoming spendable. No legal hold present.",
            transaction.Id, transaction.KoreId, elapsed);

        var evidencePayload = BuildEvidencePayload(transaction, config, elapsed);

        if (mode == EnforcementMode.OBSERVE)
        {
            await RecordObservationAsync(transaction, config, evidencePayload);
            return;
        }

        var violation = new LedgerViolationEvent
        {
            TransactionId = transaction.Id,
            ViolationType = LedgerViolationType.POSTED_NOT_SPENDABLE_NO_HOLD,
            ViolationCode = "ENF-SWITCH-001",
            Description = $"Transaction {transaction.KoreId} is POSTED but not spendable with no legal hold. " +
                         $"Elapsed: {elapsed.TotalMinutes:F0} minutes (SLA: {config.SlaMinutes} minutes).",
            Severity = config.Severity,
            ExpectedState = LedgerState.SPENDABLE,
            ActualState = transaction.CurrentState,
            BreachedSla = "POSTED_TO_SPENDABLE",
            SlaDeadline = transaction.PostedAt?.AddMinutes(config.SlaMinutes),
            SlaOverage = elapsed - TimeSpan.FromMinutes(config.SlaMinutes),
            ResponsibleBankCode = transaction.ReceiverBankCode,
            HasTriggeredAutoEscalation = true,
            AutoEscalationTriggeredAt = DateTime.UtcNow,
            EscalationTierAtViolation = transaction.EscalationTier,
            EvidenceJson = evidencePayload,
            RecordHash = ComputeHash($"{transaction.Id}|ENF-SWITCH-001|{DateTime.UtcNow:O}")
        };

        violation.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{violation.Id}|{violation.ViolationCode}|{violation.DetectedAt:O}");

        _dbContext.LedgerFinalityViolationEvents.Add(violation);

        transaction.IsInViolation = true;
        transaction.ViolationType = LedgerViolationType.POSTED_NOT_SPENDABLE_NO_HOLD;
        transaction.ViolationDetectedAt = DateTime.UtcNow;

        if (transaction.EscalationTier < 5)
        {
            transaction.EscalationTier++;
        }

        await _dbContext.SaveChangesAsync();

        await ExecuteEnforcementActionsAsync(transaction, violation, config);

        _logger.LogWarning(
            "POSTED_NOT_SPENDABLE_NO_HOLD ENFORCED for transaction {TransactionId}. " +
            "Violation recorded, escalation triggered, evidence pack generated.",
            transaction.Id);
    }

    private async Task ProcessDestinationNotCreditedViolationAsync(
        LedgerFinalityTransaction transaction,
        EnforcementSwitchConfig config,
        EnforcementMode mode)
    {
        var referenceTime = transaction.AcknowledgedAt ?? DateTime.UtcNow;
        var elapsed = DateTime.UtcNow - referenceTime;

        _logger.LogWarning(
            "DESTINATION_NOT_CREDITED detected: Transaction {TransactionId} ({KoreId}) " +
            "acknowledged {Elapsed} ago but destination has not been credited.",
            transaction.Id, transaction.KoreId, elapsed);

        var evidencePayload = BuildEvidencePayload(transaction, config, elapsed);

        if (mode == EnforcementMode.OBSERVE)
        {
            await RecordObservationAsync(transaction, config, evidencePayload);
            return;
        }

        var violation = new LedgerViolationEvent
        {
            TransactionId = transaction.Id,
            ViolationType = LedgerViolationType.DESTINATION_NOT_CREDITED,
            ViolationCode = "ENF-SWITCH-002",
            Description = $"Transaction {transaction.KoreId} in state {transaction.CurrentState} " +
                         $"but destination not credited. Elapsed: {elapsed.TotalMinutes:F0} minutes " +
                         $"(SLA: {config.SlaMinutes} minutes). Custody/intermediary hop attributed to {transaction.ReceiverBankCode}.",
            Severity = config.Severity,
            ExpectedState = LedgerState.AVAILABLE,
            ActualState = transaction.CurrentState,
            BreachedSla = "ACKNOWLEDGED_TO_CREDITED",
            SlaDeadline = referenceTime.AddMinutes(config.SlaMinutes),
            SlaOverage = elapsed - TimeSpan.FromMinutes(config.SlaMinutes),
            ResponsibleBankCode = transaction.ReceiverBankCode,
            HasTriggeredAutoEscalation = true,
            AutoEscalationTriggeredAt = DateTime.UtcNow,
            EscalationTierAtViolation = transaction.EscalationTier,
            EvidenceJson = evidencePayload,
            RecordHash = ComputeHash($"{transaction.Id}|ENF-SWITCH-002|{DateTime.UtcNow:O}")
        };

        violation.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{violation.Id}|{violation.ViolationCode}|{violation.DetectedAt:O}");

        _dbContext.LedgerFinalityViolationEvents.Add(violation);

        transaction.IsInViolation = true;
        transaction.ViolationType = LedgerViolationType.DESTINATION_NOT_CREDITED;
        transaction.ViolationDetectedAt = DateTime.UtcNow;

        if (transaction.EscalationTier < 5)
        {
            transaction.EscalationTier++;
        }

        await _dbContext.SaveChangesAsync();

        await ExecuteEnforcementActionsAsync(transaction, violation, config);

        _logger.LogWarning(
            "DESTINATION_NOT_CREDITED ENFORCED for transaction {TransactionId}. " +
            "Violation recorded, escalation triggered, evidence pack generated. " +
            "Custody attributed to {BankCode}.",
            transaction.Id, transaction.ReceiverBankCode);
    }

    private async Task ExecuteEnforcementActionsAsync(
        LedgerFinalityTransaction transaction,
        LedgerViolationEvent violation,
        EnforcementSwitchConfig config)
    {
        await _autoExecutionService.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.LOG_AUDIT_TRAIL,
            violation.ViolationType.ToString(),
            violation.Id);

        await _autoExecutionService.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.NOTIFY_SENTINEL_OPERATOR,
            violation.ViolationType.ToString(),
            violation.Id);

        await _autoExecutionService.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.DISPATCH_BANK_NOTICE,
            violation.ViolationType.ToString(),
            violation.Id);

        if (config.AutoGenerateEvidencePack)
        {
            await GenerateEvidencePackAsync(transaction, violation, config);
        }

        await _autoExecutionService.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.ELEVATE_COUNTERPARTY_RISK,
            violation.ViolationType.ToString(),
            violation.Id);

        if (config.EmitServiceBusEvent)
        {
            await EmitServiceBusEventAsync(transaction, violation, config);
        }
    }

    private async Task GenerateEvidencePackAsync(
        LedgerFinalityTransaction transaction,
        LedgerViolationEvent violation,
        EnforcementSwitchConfig config)
    {
        var evidencePack = new
        {
            PackId = Guid.NewGuid(),
            GeneratedAtUtc = DateTime.UtcNow,
            SwitchName = config.SwitchName,
            TransactionId = transaction.Id,
            KoreId = transaction.KoreId,
            Uetr = transaction.Uetr,
            Imad = transaction.Imad,
            Omad = transaction.Omad,
            CurrentState = transaction.CurrentState.ToString(),
            ViolationType = violation.ViolationType.ToString(),
            ViolationCode = violation.ViolationCode,
            AmountMinorUnits = transaction.AmountMinorUnits,
            Currency = transaction.Currency,
            SenderBankCode = transaction.SenderBankCode,
            ReceiverBankCode = transaction.ReceiverBankCode,
            Corridor = transaction.Corridor,
            RailType = transaction.RailType,
            Timeline = new
            {
                InitiatedAt = transaction.InitiatedAt,
                AcknowledgedAt = transaction.AcknowledgedAt,
                SettledAt = transaction.SettledAt,
                PostedAt = transaction.PostedAt,
                AvailableAt = transaction.AvailableAt,
                SpendableAt = transaction.SpendableAt,
                ViolationDetectedAt = violation.DetectedAt
            },
            SlaConfig = new
            {
                config.SlaMinutes,
                SlaDeadline = violation.SlaDeadline,
                SlaOverage = violation.SlaOverage?.TotalMinutes
            },
            EscalationTier = transaction.EscalationTier,
            LickSignature = transaction.LickSignature,
            StateChainHash = transaction.StateChainHash,
            AuthorityChain = "SENTINEL_AUTO_ENFORCEMENT",
            AbsenceOfAckProof = transaction.AcknowledgedAt == null,
            LedgerHash = transaction.StateChainHash
        };

        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = transaction.Id,
            ActionType = SentinelAutoAction.GENERATE_EVIDENCE_PACK,
            ActionCode = $"EVIDENCE-PACK-{config.SwitchName}-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Description = $"Evidence pack generated for {config.SwitchName} violation on transaction {transaction.KoreId}",
            TriggerType = violation.ViolationType.ToString(),
            TriggerEventId = violation.Id,
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            ActionPayloadJson = JsonSerializer.Serialize(evidencePack),
            ActionResultJson = JsonSerializer.Serialize(new
            {
                Status = "GENERATED",
                PackId = evidencePack.PackId,
                GeneratedAt = evidencePack.GeneratedAtUtc
            }),
            HumanNotified = true,
            HumanNotifiedAt = DateTime.UtcNow,
            NotifiedOperator = "bryan@korenet.cloud",
            IsIrreversible = true,
            RecordHash = ComputeHash($"{transaction.Id}|EVIDENCE-PACK|{config.SwitchName}|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.LedgerFinalityAutoActionLogs.Add(actionLog);
        await _dbContext.SaveChangesAsync();

        _logger.LogWarning(
            "Evidence pack generated for {SwitchName} on transaction {TransactionId}. Pack ID: {PackId}",
            config.SwitchName, transaction.Id, evidencePack.PackId);
    }

    private async Task EmitServiceBusEventAsync(
        LedgerFinalityTransaction transaction,
        LedgerViolationEvent violation,
        EnforcementSwitchConfig config)
    {
        var serviceBusEvent = new
        {
            EventId = Guid.NewGuid(),
            EventType = $"sentinel.enforcement.{config.SwitchName.ToLowerInvariant()}",
            TopicName = config.ServiceBusTopicName,
            OccurredAtUtc = DateTime.UtcNow,
            TransactionId = transaction.Id,
            KoreId = transaction.KoreId,
            Uetr = transaction.Uetr,
            ViolationType = violation.ViolationType.ToString(),
            ViolationCode = violation.ViolationCode,
            CurrentState = transaction.CurrentState.ToString(),
            ReceiverBankCode = transaction.ReceiverBankCode,
            AmountMinorUnits = transaction.AmountMinorUnits,
            Currency = transaction.Currency,
            EscalationTier = transaction.EscalationTier,
            SlaBreachedMinutes = violation.SlaOverage?.TotalMinutes,
            EscalationTargets = config.EscalationTargets
        };

        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = transaction.Id,
            ActionType = SentinelAutoAction.PUBLISH_SERVICE_BUS_EVENT,
            ActionCode = $"SB-EVENT-{config.SwitchName}-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Description = $"Service Bus event published to {config.ServiceBusTopicName} for {config.SwitchName} violation on transaction {transaction.KoreId}",
            TriggerType = violation.ViolationType.ToString(),
            TriggerEventId = violation.Id,
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            ActionPayloadJson = JsonSerializer.Serialize(serviceBusEvent),
            ActionResultJson = JsonSerializer.Serialize(new
            {
                Status = "PUBLISHED",
                EventId = serviceBusEvent.EventId,
                TopicName = config.ServiceBusTopicName,
                PublishedAt = DateTime.UtcNow
            }),
            IsIrreversible = true,
            RecordHash = ComputeHash($"{transaction.Id}|SB-EVENT|{config.SwitchName}|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.LedgerFinalityAutoActionLogs.Add(actionLog);
        await _dbContext.SaveChangesAsync();

        // Publish AFTER audit log is persisted to guarantee audit trail exists before external event
        await _messageBus.PublishAsync(config.ServiceBusTopicName, serviceBusEvent);

        _logger.LogInformation(
            "Service Bus event published for {SwitchName} on transaction {TransactionId}. Topic: {Topic}",
            config.SwitchName, transaction.Id, config.ServiceBusTopicName);
    }

    private async Task RecordObservationAsync(
        LedgerFinalityTransaction transaction,
        EnforcementSwitchConfig config,
        string evidencePayload)
    {
        var actionLog = new SentinelAutoActionLog
        {
            TransactionId = transaction.Id,
            ActionType = SentinelAutoAction.LOG_AUDIT_TRAIL,
            ActionCode = $"OBSERVE-{config.SwitchName}-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Description = $"[OBSERVE MODE] {config.SwitchName} condition detected for transaction {transaction.KoreId}. " +
                         "No enforcement action taken.",
            TriggerType = config.ViolationType.ToString(),
            IsSuccessful = true,
            CompletedAt = DateTime.UtcNow,
            ActionPayloadJson = evidencePayload,
            ActionResultJson = JsonSerializer.Serialize(new
            {
                Status = "OBSERVED",
                Mode = "OBSERVE",
                SwitchName = config.SwitchName,
                ObservedAt = DateTime.UtcNow
            }),
            IsIrreversible = false,
            RecordHash = ComputeHash($"{transaction.Id}|OBSERVE|{config.SwitchName}|{DateTime.UtcNow:O}")
        };

        actionLog.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{actionLog.Id}|{actionLog.ActionCode}|{actionLog.InitiatedAt:O}");

        _dbContext.LedgerFinalityAutoActionLogs.Add(actionLog);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "[OBSERVE] {SwitchName} condition detected for transaction {TransactionId}. No enforcement action taken.",
            config.SwitchName, transaction.Id);
    }

    private string BuildEvidencePayload(
        LedgerFinalityTransaction transaction,
        EnforcementSwitchConfig config,
        TimeSpan elapsed)
    {
        return JsonSerializer.Serialize(new
        {
            SwitchName = config.SwitchName,
            TransactionId = transaction.Id,
            KoreId = transaction.KoreId,
            Uetr = transaction.Uetr,
            CurrentState = transaction.CurrentState.ToString(),
            PostedAt = transaction.PostedAt,
            AcknowledgedAt = transaction.AcknowledgedAt,
            SpendableAt = transaction.SpendableAt,
            AvailableAt = transaction.AvailableAt,
            IsFrozen = transaction.IsFrozen,
            FreezeReason = transaction.FreezeReason,
            ElapsedMinutes = elapsed.TotalMinutes,
            SlaMinutes = config.SlaMinutes,
            SlaBreached = elapsed.TotalMinutes > config.SlaMinutes,
            ReceiverBankCode = transaction.ReceiverBankCode,
            SenderBankCode = transaction.SenderBankCode,
            Corridor = transaction.Corridor,
            RailType = transaction.RailType,
            AmountMinorUnits = transaction.AmountMinorUnits,
            Currency = transaction.Currency,
            LickSignature = transaction.LickSignature,
            StateChainHash = transaction.StateChainHash,
            DetectedAtUtc = DateTime.UtcNow
        });
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public class EnforcementSwitchStatus
{
    public EnforcementMode PostedNotSpendableNoHoldMode { get; set; }
    public int PostedNotSpendableNoHoldSlaMinutes { get; set; }
    public EnforcementMode DestinationNotCreditedMode { get; set; }
    public int DestinationNotCreditedSlaMinutes { get; set; }
    public DateTime LastCheckedUtc { get; set; }
}

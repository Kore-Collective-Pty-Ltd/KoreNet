using System.Text.Json;
using Azure.Messaging.ServiceBus;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class UVEventService : IUVEventService
{
    private readonly ILogger<UVEventService> _logger;
    private readonly OrchestratorConfig _config;
    private readonly ServiceBusSender? _eventSender;
    private readonly ServiceBusSender? _auditSender;

    public UVEventService(
        ILogger<UVEventService> logger,
        IOptions<OrchestratorConfig> config,
        IConfiguration configuration)
    {
        _logger = logger;
        _config = config.Value;

        var connectionString = configuration["ServiceBus:ConnectionString"];
        if (!string.IsNullOrEmpty(connectionString))
        {
            var client = new ServiceBusClient(connectionString);
            _eventSender = client.CreateSender(_config.UVEventTopic);
            _auditSender = client.CreateSender(_config.AuditTopic);
        }
    }

    public async Task EmitEventAsync(UVEvent uvEvent, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Emitting UV event {EventType} for bank case {BankCaseId}", 
            uvEvent.EventType, uvEvent.BankCaseId);

        var message = new ServiceBusMessage(JsonSerializer.Serialize(uvEvent))
        {
            ContentType = "application/json",
            Subject = uvEvent.EventType.ToString(),
            MessageId = uvEvent.Id,
            CorrelationId = uvEvent.BankCaseId
        };

        message.ApplicationProperties["EventType"] = uvEvent.EventType.ToString();
        message.ApplicationProperties["BankCaseId"] = uvEvent.BankCaseId;
        message.ApplicationProperties["Timestamp"] = uvEvent.Timestamp.ToString("O");

        if (_eventSender != null)
        {
            await _eventSender.SendMessageAsync(message, cancellationToken);
        }

        await EmitAuditEventAsync(uvEvent, cancellationToken);
    }

    private async Task EmitAuditEventAsync(UVEvent uvEvent, CancellationToken cancellationToken)
    {
        if (_auditSender == null)
            return;

        var auditMessage = new ServiceBusMessage(JsonSerializer.Serialize(new
        {
            uvEvent.Id,
            uvEvent.EventType,
            uvEvent.BankCaseId,
            uvEvent.Timestamp,
            Source = "AccountsOrchestrator",
            uvEvent.Payload
        }))
        {
            ContentType = "application/json",
            Subject = "AUDIT_" + uvEvent.EventType.ToString(),
            MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            CorrelationId = uvEvent.Id
        };

        await _auditSender.SendMessageAsync(auditMessage, cancellationToken);
    }

    public Task EmitBankCaseStartedAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.BANKCASE_STARTED,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "BankName", bankCase.BankName },
                { "BIC", bankCase.BIC },
                { "ConnectorName", bankCase.ConnectorName }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitCapabilityProofCompleteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.CAPABILITY_PROOF_COMPLETE,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "ProofId", bankCase.CapabilityProof?.Id ?? string.Empty },
                { "ProofHash", bankCase.CapabilityProof?.Hash ?? string.Empty },
                { "IsValid", bankCase.CapabilityProof?.IsValid ?? false }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitProfileLinkCompleteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.PROFILE_LINK_COMPLETE,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "ProfileFound", bankCase.ProfileLink?.ProfileFound ?? false },
                { "CustomerId", bankCase.ProfileLink?.CustomerId ?? string.Empty },
                { "ExistingAccountCount", bankCase.ProfileLink?.ExistingAccounts.Count ?? 0 }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitPackReadyForSignatureAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.PACK_READY_FOR_SIGNATURE,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "PackageId", bankCase.GeneratedPack?.Id ?? string.Empty },
                { "PackageHash", bankCase.GeneratedPack?.PackageHash ?? string.Empty },
                { "MandateCount", bankCase.GeneratedPack?.MandateLetters.Count ?? 0 }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitAwaitingHumanAckAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.AWAITING_HUMAN_ACK,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "Phase", bankCase.CurrentPhase.ToString() },
                { "HoldReason", bankCase.HoldReason ?? string.Empty }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitSubmittedAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.SUBMITTED,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "SubmissionId", bankCase.Submission?.Id ?? string.Empty },
                { "Channel", bankCase.Submission?.Channel.ToString() ?? string.Empty },
                { "ReceiptId", bankCase.Submission?.ReceiptId ?? string.Empty }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitAwaitingBankConfirmationAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.AWAITING_BANK_CONFIRMATION,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "SubmissionId", bankCase.Submission?.Id ?? string.Empty },
                { "ExpectedIdentifiers", new[] { "CIF", "AccountNumbers", "MandateIds", "FacilityIds" } }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitVerifiedAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.VERIFIED,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "VerifiedAccountCount", bankCase.VerifiedAccounts.Count },
                { "ConfirmationId", bankCase.BankConfirmation?.Id ?? string.Empty },
                { "CIF", bankCase.BankConfirmation?.CIF ?? string.Empty }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitReconciledAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.RECONCILED,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "ReconciliationId", bankCase.ReconciliationReport?.Id ?? string.Empty },
                { "IsReconciled", bankCase.ReconciliationReport?.IsReconciled ?? false },
                { "DiscrepancyCount", bankCase.ReconciliationReport?.Discrepancies.Count ?? 0 }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitBroadcastCompleteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.BROADCAST_COMPLETE,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "BroadcastId", bankCase.BroadcastReport?.Id ?? string.Empty },
                { "AllTargetsSuccessful", bankCase.BroadcastReport?.AllTargetsSuccessful ?? false },
                { "TargetCount", bankCase.BroadcastReport?.Targets.Count ?? 0 }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitAnchoredAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.ANCHORED,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "AnchorReceiptCount", bankCase.AnchorReceipts.Count },
                { "LatestTransactionHash", bankCase.AnchorReceipts.LastOrDefault()?.TransactionHash ?? string.Empty }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitDeltaAppliedAsync(Delta delta, DeltaImpactReport report, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.DELTA_APPLIED,
            BankCaseId = string.Join(",", report.ImpactedBankCaseIds),
            DeltaId = delta.Id,
            Payload = new Dictionary<string, object>
            {
                { "DeltaType", delta.Type.ToString() },
                { "ImpactedCaseCount", report.ImpactedBankCaseIds.Count },
                { "ActionCount", report.Actions.Count }
            }
        };

        return EmitEventAsync(uvEvent, cancellationToken);
    }

    public Task EmitErrorAsync(BankCase bankCase, string errorMessage, CancellationToken cancellationToken = default)
    {
        var uvEvent = new UVEvent
        {
            EventType = UVEventType.ERROR_OCCURRED,
            BankCaseId = bankCase.Id,
            Payload = new Dictionary<string, object>
            {
                { "Phase", bankCase.CurrentPhase.ToString() },
                { "State", bankCase.State.ToString() },
                { "ErrorMessage", errorMessage }
            }
        };

        bankCase.Events.Add(uvEvent);
        return EmitEventAsync(uvEvent, cancellationToken);
    }
}

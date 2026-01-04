using System.Text.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using Sentinel.Core.Services;

namespace Sentinel.Core.Triggers;

/// <summary>
/// KRPT Trigger for Treasury Genesis Enforcement events.
/// Fires when a bank is BLOCKED or GENESIS_COMPLETE during treasury operational enablement.
/// </summary>
public class TreasuryGenesisEnforcementTrigger
{
    private readonly ILogger<TreasuryGenesisEnforcementTrigger> _logger;
    private readonly IKrptBlockRegistrationService _krptBlockService;
    private readonly IAuditLogService _auditLogService;

    public const string EventType = "TREASURY_GENESIS_ENFORCEMENT";
    public const string TriggerId = "KRPT-TRIGGER-TREASURY-GENESIS-001";
    public const string TriggerName = "Treasury Genesis Enforcement Trigger";

    public TreasuryGenesisEnforcementTrigger(
        ILogger<TreasuryGenesisEnforcementTrigger> logger,
        IKrptBlockRegistrationService krptBlockService,
        IAuditLogService auditLogService)
    {
        _logger = logger;
        _krptBlockService = krptBlockService;
        _auditLogService = auditLogService;
    }

    /// <summary>
    /// Evaluates whether the trigger should fire based on the event payload.
    /// </summary>
    public async Task<bool> ShouldFireAsync(TreasuryGenesisEnforcementEvent eventPayload, CancellationToken ct = default)
    {
        if (eventPayload == null)
        {
            _logger.LogWarning("Received null event payload for Treasury Genesis Enforcement trigger");
            return false;
        }

        // Trigger fires on BLOCKED or GENESIS_COMPLETE status
        var shouldFire = eventPayload.Status == TreasuryGenesisStatus.Blocked ||
                         eventPayload.Status == TreasuryGenesisStatus.GenesisComplete;

        _logger.LogInformation(
            "Treasury Genesis Enforcement trigger evaluation: Bank={Bank}, Status={Status}, ShouldFire={ShouldFire}",
            eventPayload.Bank, eventPayload.Status, shouldFire);

        return await Task.FromResult(shouldFire);
    }

    /// <summary>
    /// Fires the trigger and executes associated actions.
    /// </summary>
    public async Task<TriggerResult> FireAsync(TreasuryGenesisEnforcementEvent eventPayload, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Firing Treasury Genesis Enforcement trigger: Bank={Bank}, Status={Status}, CorrelationId={CorrelationId}",
            eventPayload.Bank, eventPayload.Status, eventPayload.CorrelationId);

        var result = new TriggerResult
        {
            TriggerId = TriggerId,
            TriggerName = TriggerName,
            EventType = EventType,
            FiredAt = DateTime.UtcNow,
            CorrelationId = eventPayload.CorrelationId
        };

        try
        {
            // Write audit record to KoreLedger
            await WriteAuditRecordAsync(eventPayload, ct);
            result.AuditRecordWritten = true;

            // Check if human ACK is required (for BLOCKED status)
            if (eventPayload.Status == TreasuryGenesisStatus.Blocked)
            {
                result.HumanAckRequired = true;
                result.HumanAckGate = "EXECUTE_WITH_HUMAN_ACK";
                
                _logger.LogWarning(
                    "Treasury Genesis BLOCKED for bank {Bank}. Human ACK required. Reason codes: {ReasonCodes}",
                    eventPayload.Bank, string.Join(", ", eventPayload.ReasonCodes ?? Array.Empty<string>()));
            }
            else if (eventPayload.Status == TreasuryGenesisStatus.GenesisComplete)
            {
                result.HumanAckRequired = false;
                
                _logger.LogInformation(
                    "Treasury Genesis COMPLETE for bank {Bank}. No human ACK required.",
                    eventPayload.Bank);
            }

            result.Success = true;
            result.Message = $"Trigger fired successfully for bank {eventPayload.Bank} with status {eventPayload.Status}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error firing Treasury Genesis Enforcement trigger for bank {Bank}", eventPayload.Bank);
            result.Success = false;
            result.Message = $"Trigger error: {ex.Message}";
            result.Error = ex.Message;
        }

        return result;
    }

    /// <summary>
    /// Writes an audit record to KoreLedger/CoreLedger.
    /// </summary>
    private async Task WriteAuditRecordAsync(TreasuryGenesisEnforcementEvent eventPayload, CancellationToken ct)
    {
        var auditEntry = new ActivityLogEntry
        {
            Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Type = EventType,
            Action = "TreasuryGenesisEnforcement",
            ResourceId = eventPayload.Bank,
            UserId = "system",
            Timestamp = DateTime.UtcNow,
            Success = eventPayload.Status != TreasuryGenesisStatus.Blocked,
            Component = "Sentinel.Core.Triggers",
            Description = $"Treasury Genesis Enforcement for bank {eventPayload.Bank} with status {eventPayload.Status}",
            CorrelationId = eventPayload.CorrelationId.ToString(),
            AuditCategory = "TreasuryGenesis",
            RiskLevel = eventPayload.Status == TreasuryGenesisStatus.Blocked ? "High" : "Low",
            AuditMetadata = new Dictionary<string, object>
            {
                { "Bank", eventPayload.Bank },
                { "Status", eventPayload.Status.ToString() },
                { "ReasonCodes", eventPayload.ReasonCodes ?? Array.Empty<string>() }
            }
        };

        await _auditLogService.LogActivityAsync(auditEntry);
        
        _logger.LogInformation(
            "Audit record written for Treasury Genesis Enforcement: Id={AuditId}, Bank={Bank}",
            auditEntry.Id, eventPayload.Bank);
    }

    /// <summary>
    /// Registers the trigger with the KRPT block registration service.
    /// </summary>
    public async Task<ProcessResult> RegisterTriggerAsync(CancellationToken ct = default)
    {
        var triggerBlock = new KrptBlock
        {
            AnchorId = TriggerId,
            Type = KrptBlockTypes.DelegationAnchor,
            Edition = "TOTALITY",
            Version = "1.0",
            Issuer = new KrptIssuer
            {
                Authority = KrptAuthorities.BryanWMaiden,
                Role = KrptRoles.SovereignController
            },
            Subject = new KrptSubject
            {
                Entity = "TreasuryGenesisEnforcer",
                Role = KrptRoles.Tier1Administrator
            },
            Status = "ACTIVE",
            Timestamp = DateTime.UtcNow,
            Propagation = KrptPropagationTargets.SentinelCore.ToList()
        };

        return await _krptBlockService.RegisterBlockAsync(triggerBlock, ct);
    }
}

/// <summary>
/// Event payload for Treasury Genesis Enforcement events.
/// </summary>
public class TreasuryGenesisEnforcementEvent
{
    public string Bank { get; set; } = string.Empty;
    public TreasuryGenesisStatus Status { get; set; }
    public string[]? ReasonCodes { get; set; }
    public string[]? RequiredBankActions { get; set; }
    public string? EscalationTarget { get; set; }
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Status enum for Treasury Genesis enforcement.
/// </summary>
public enum TreasuryGenesisStatus
{
    Pending,
    PreGenesis,
    GenesisComplete,
    Blocked
}

/// <summary>
/// Result of trigger execution.
/// </summary>
public class TriggerResult
{
    public string TriggerId { get; set; } = string.Empty;
    public string TriggerName { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public DateTime FiredAt { get; set; }
    public Guid CorrelationId { get; set; }
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public string? Error { get; set; }
    public bool AuditRecordWritten { get; set; }
    public bool HumanAckRequired { get; set; }
    public string? HumanAckGate { get; set; }
}

/// <summary>
/// Audit record for KoreLedger/CoreLedger.
/// </summary>
public class AuditRecord
{
    public Guid Id { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string TriggerId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Guid CorrelationId { get; set; }
    public string Payload { get; set; } = string.Empty;
    public Dictionary<string, string> Metadata { get; set; } = new();
}

using System.Text.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using Sentinel.Core.Triggers;

namespace Sentinel.Core.Handlers;

/// <summary>
/// Handler for Treasury Genesis Enforcement events.
/// Processes incoming events and coordinates trigger execution, audit logging, and notifications.
/// </summary>
public class TreasuryGenesisEnforcementHandler
{
    private readonly ILogger<TreasuryGenesisEnforcementHandler> _logger;
    private readonly TreasuryGenesisEnforcementTrigger _trigger;
    private readonly IKrptBlockRegistrationService _krptBlockService;
    private readonly IAuditLogService _auditLogService;
    private readonly IPersonaAlertService _alertService;

    public TreasuryGenesisEnforcementHandler(
        ILogger<TreasuryGenesisEnforcementHandler> logger,
        TreasuryGenesisEnforcementTrigger trigger,
        IKrptBlockRegistrationService krptBlockService,
        IAuditLogService auditLogService,
        IPersonaAlertService alertService)
    {
        _logger = logger;
        _trigger = trigger;
        _krptBlockService = krptBlockService;
        _auditLogService = auditLogService;
        _alertService = alertService;
    }

    /// <summary>
    /// Handles an incoming Treasury Genesis Enforcement event.
    /// </summary>
    public async Task<HandlerResult> HandleAsync(TreasuryGenesisEnforcementEvent eventPayload, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Handling Treasury Genesis Enforcement event: Bank={Bank}, Status={Status}",
            eventPayload.Bank, eventPayload.Status);

        var result = new HandlerResult
        {
            EventType = TreasuryGenesisEnforcementTrigger.EventType,
            Bank = eventPayload.Bank,
            Status = eventPayload.Status.ToString(),
            CorrelationId = eventPayload.CorrelationId,
            HandledAt = DateTime.UtcNow
        };

        try
        {
            // Check if trigger should fire
            var shouldFire = await _trigger.ShouldFireAsync(eventPayload, ct);
            
            if (!shouldFire)
            {
                result.TriggerFired = false;
                result.Message = "Trigger conditions not met";
                return result;
            }

            // Fire the trigger
            var triggerResult = await _trigger.FireAsync(eventPayload, ct);
            result.TriggerFired = true;
            result.TriggerResult = triggerResult;

            // Handle based on status
            if (eventPayload.Status == TreasuryGenesisStatus.Blocked)
            {
                await HandleBlockedStatusAsync(eventPayload, result, ct);
            }
            else if (eventPayload.Status == TreasuryGenesisStatus.GenesisComplete)
            {
                await HandleGenesisCompleteStatusAsync(eventPayload, result, ct);
            }

            result.Success = true;
            result.Message = $"Event handled successfully for bank {eventPayload.Bank}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error handling Treasury Genesis Enforcement event for bank {Bank}", eventPayload.Bank);
            result.Success = false;
            result.Message = $"Handler error: {ex.Message}";
            result.Error = ex.Message;
        }

        return result;
    }

    /// <summary>
    /// Handles BLOCKED status - requires human acknowledgment.
    /// </summary>
    private async Task HandleBlockedStatusAsync(
        TreasuryGenesisEnforcementEvent eventPayload,
        HandlerResult result,
        CancellationToken ct)
    {
        _logger.LogWarning(
            "Treasury Genesis BLOCKED for bank {Bank}. Initiating human ACK gate.",
            eventPayload.Bank);

        // Create human ACK request
        var ackRequest = new HumanAckRequest
        {
            Id = Guid.Empty,
            EventType = TreasuryGenesisEnforcementTrigger.EventType,
            CorrelationId = eventPayload.CorrelationId,
            Bank = eventPayload.Bank,
            Status = eventPayload.Status.ToString(),
            ReasonCodes = eventPayload.ReasonCodes ?? Array.Empty<string>(),
            RequiredBankActions = eventPayload.RequiredBankActions ?? Array.Empty<string>(),
            EscalationTarget = eventPayload.EscalationTarget,
            CreatedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow.AddHours(1),
            Gate = "EXECUTE_WITH_HUMAN_ACK"
        };

        // Send alert to escalation target
        if (!string.IsNullOrEmpty(eventPayload.EscalationTarget))
        {
            await _alertService.TriggerPersonaAlert(
                personaName: eventPayload.EscalationTarget,
                alertType: "TREASURY_GENESIS_BLOCKED",
                message: $"Treasury Genesis enforcement blocked for bank {eventPayload.Bank}. " +
                         $"Reason codes: {string.Join(", ", eventPayload.ReasonCodes ?? Array.Empty<string>())}. " +
                         $"Required actions: {string.Join(", ", eventPayload.RequiredBankActions ?? Array.Empty<string>())}",
                context: new
                {
                    Bank = eventPayload.Bank,
                    Status = eventPayload.Status.ToString(),
                    ReasonCodes = eventPayload.ReasonCodes,
                    RequiredBankActions = eventPayload.RequiredBankActions,
                    CorrelationId = eventPayload.CorrelationId
                });
        }

        result.HumanAckRequired = true;
        result.HumanAckRequest = ackRequest;

        _logger.LogInformation(
            "Human ACK request created: Id={AckId}, ExpiresAt={ExpiresAt}",
            ackRequest.Id, ackRequest.ExpiresAt);
    }

    /// <summary>
    /// Handles GENESIS_COMPLETE status - no human ACK required.
    /// </summary>
    private async Task HandleGenesisCompleteStatusAsync(
        TreasuryGenesisEnforcementEvent eventPayload,
        HandlerResult result,
        CancellationToken ct)
    {
        _logger.LogInformation(
            "Treasury Genesis COMPLETE for bank {Bank}. Finalizing enforcement.",
            eventPayload.Bank);

        // Send success notification
        await _alertService.TriggerPersonaAlert(
            personaName: "treasury-office",
            alertType: "TREASURY_GENESIS_COMPLETE",
            message: $"Treasury Genesis enforcement completed successfully for bank {eventPayload.Bank}. " +
                     $"The treasury relationship is now fully operationally enabled.",
            context: new
            {
                Bank = eventPayload.Bank,
                Status = eventPayload.Status.ToString(),
                CorrelationId = eventPayload.CorrelationId
            });

        result.HumanAckRequired = false;

        _logger.LogInformation(
            "Treasury Genesis enforcement finalized for bank {Bank}",
            eventPayload.Bank);
    }

    /// <summary>
    /// Processes a human acknowledgment for a blocked enforcement.
    /// </summary>
    public async Task<HandlerResult> ProcessHumanAckAsync(
        Guid ackRequestId,
        string acknowledgedBy,
        bool approved,
        string? comments,
        CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Processing human ACK: RequestId={RequestId}, AcknowledgedBy={AcknowledgedBy}, Approved={Approved}",
            ackRequestId, acknowledgedBy, approved);

        var result = new HandlerResult
        {
            EventType = TreasuryGenesisEnforcementTrigger.EventType,
            CorrelationId = Guid.Empty,
            HandledAt = DateTime.UtcNow
        };

        try
        {
            // Validate acknowledger authority
            var isAuthorized = await ValidateAcknowledgerAuthorityAsync(acknowledgedBy, ct);
            if (!isAuthorized)
            {
                result.Success = false;
                result.Message = $"Acknowledger {acknowledgedBy} is not authorized to process this ACK";
                return result;
            }

            // Write audit record for ACK
            await _auditLogService.LogActivityAsync(new ActivityLogEntry
            {
                Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Type = "TREASURY_GENESIS_HUMAN_ACK",
                Action = "HumanAcknowledgment",
                ResourceId = ackRequestId.ToString(),
                UserId = acknowledgedBy,
                Timestamp = DateTime.UtcNow,
                Success = approved,
                Component = "Sentinel.Core.Handlers",
                Description = $"Human ACK for Treasury Genesis enforcement: {(approved ? "Approved" : "Rejected")}",
                CorrelationId = result.CorrelationId.ToString(),
                AuditCategory = "TreasuryGenesis",
                RiskLevel = approved ? "Low" : "High",
                AuditMetadata = new Dictionary<string, object>
                {
                    { "AckRequestId", ackRequestId.ToString() },
                    { "AcknowledgedBy", acknowledgedBy },
                    { "Approved", approved },
                    { "Comments", comments ?? string.Empty }
                }
            });

            result.Success = true;
            result.Message = approved
                ? "Human ACK processed - enforcement approved"
                : "Human ACK processed - enforcement rejected";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing human ACK for request {RequestId}", ackRequestId);
            result.Success = false;
            result.Message = $"ACK processing error: {ex.Message}";
            result.Error = ex.Message;
        }

        return result;
    }

    /// <summary>
    /// Validates that the acknowledger has authority to process the ACK.
    /// </summary>
    private async Task<bool> ValidateAcknowledgerAuthorityAsync(string acknowledgedBy, CancellationToken ct)
    {
        // Check if acknowledger is an authorized authority
        var authorizedAuthorities = new[]
        {
            KrptAuthorities.BryanWMaiden,
            KrptAuthorities.GeneralBenjii,
            KrptAuthorities.KoreSocietyDAO,
            KrptAuthorities.NotaryPublic
        };

        return await Task.FromResult(authorizedAuthorities.Contains(acknowledgedBy));
    }
}

/// <summary>
/// Result of handler execution.
/// </summary>
public class HandlerResult
{
    public string EventType { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
    public DateTime HandledAt { get; set; }
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public string? Error { get; set; }
    public bool TriggerFired { get; set; }
    public TriggerResult? TriggerResult { get; set; }
    public bool HumanAckRequired { get; set; }
    public HumanAckRequest? HumanAckRequest { get; set; }
}

/// <summary>
/// Human acknowledgment request.
/// </summary>
public class HumanAckRequest
{
    public Guid Id { get; set; }
    public string EventType { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
    public string Bank { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string[] ReasonCodes { get; set; } = Array.Empty<string>();
    public string[] RequiredBankActions { get; set; } = Array.Empty<string>();
    public string? EscalationTarget { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    public string Gate { get; set; } = string.Empty;
}

/// <summary>
/// Persona alert for notifications.
/// </summary>
public class PersonaAlert
{
    public string AlertType { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public string Target { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
    public DateTime Timestamp { get; set; }
}

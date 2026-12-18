using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Config;
using Sentinel.Escalation.Module.Services;

namespace Sentinel.Escalation.Module.KRPT;

/// <summary>
/// KRPT trigger adapter that consumes KRPT triggers and calls the workflow API.
/// Enforces rules:
/// - KRPT must never skip tiers
/// - KRPT must never authorize Tier 5 readiness
/// - KRPT must never mutate anything outside the workflow API
/// </summary>
public sealed class KrptTriggerAdapter
{
    private readonly ILogger<KrptTriggerAdapter> _logger;
    private readonly SentinelWorkflowService _workflowService;
    private readonly KrptTriggersConfig _triggersConfig;

    public KrptTriggerAdapter(
        ILogger<KrptTriggerAdapter> logger,
        SentinelWorkflowService workflowService,
        SentinelConfigBundle config)
    {
        _logger = logger;
        _workflowService = workflowService;
        _triggersConfig = config.KrptTriggers;
    }

    /// <summary>
    /// Process a KRPT trigger event.
    /// </summary>
    public async Task<KrptTriggerResult> ProcessTriggerAsync(
        KrptTriggerEvent triggerEvent,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Processing KRPT trigger: {Event} for KoreId: {KoreId}",
            triggerEvent.EventType, triggerEvent.KoreId);

        // Find matching trigger definition
        var triggerDef = _triggersConfig.Triggers
            .FirstOrDefault(t => t.Event.Equals(triggerEvent.EventType, StringComparison.OrdinalIgnoreCase));

        if (triggerDef == null)
        {
            _logger.LogWarning("No trigger definition found for event: {Event}", triggerEvent.EventType);
            return KrptTriggerResult.NoAction($"No trigger definition for event: {triggerEvent.EventType}");
        }

        // Validate constraints
        var constraintViolation = ValidateConstraints(triggerDef, triggerEvent);
        if (constraintViolation != null)
        {
            _logger.LogWarning("Constraint violation for trigger {Event}: {Violation}",
                triggerEvent.EventType, constraintViolation);
            return KrptTriggerResult.Rejected(constraintViolation);
        }

        // Map trigger to workflow action
        var request = MapTriggerToRequest(triggerDef, triggerEvent);
        if (request == null)
        {
            return KrptTriggerResult.NoAction("Trigger does not map to a workflow action");
        }

        // Execute workflow action
        var response = await _workflowService.ProcessActionAsync(request, cancellationToken);

        if (response.Ok)
        {
            _logger.LogInformation("KRPT trigger {Event} processed successfully for KoreId: {KoreId}",
                triggerEvent.EventType, triggerEvent.KoreId);
            return KrptTriggerResult.Success(response);
        }
        else
        {
            _logger.LogWarning("KRPT trigger {Event} failed for KoreId: {KoreId}: {Errors}",
                triggerEvent.EventType, triggerEvent.KoreId, string.Join(", ", response.Errors));
            return KrptTriggerResult.Failed(response.Errors);
        }
    }

    private string? ValidateConstraints(KrptTriggerDefinition triggerDef, KrptTriggerEvent triggerEvent)
    {
        foreach (var constraint in triggerDef.Constraints)
        {
            switch (constraint.ToUpperInvariant())
            {
                case "NO_TIER_SKIP":
                    // Validate that target tier is current tier + 1
                    if (triggerDef.TargetTier.HasValue &&
                        triggerEvent.CurrentTier.HasValue &&
                        triggerDef.TargetTier.Value > triggerEvent.CurrentTier.Value + 1)
                    {
                        return $"Tier skip not allowed: cannot go from tier {triggerEvent.CurrentTier} to tier {triggerDef.TargetTier}";
                    }
                    break;

                case "NO_TIER5_AUTO":
                    // KRPT cannot authorize Tier 5 readiness
                    if (triggerDef.Action.Equals("MARK_READY_FOR_SUBMISSION", StringComparison.OrdinalIgnoreCase))
                    {
                        return "KRPT cannot authorize Tier 5 readiness - requires Bryan human gate";
                    }
                    break;

                case "PREP_ONLY":
                    // Tier 5 can only be PREP, not submission
                    if (triggerDef.TargetTier == 5 &&
                        !triggerDef.Action.Equals("PREP_TIER5_REGULATORY_PACK", StringComparison.OrdinalIgnoreCase) &&
                        !triggerDef.Action.Equals("ENTER_TIER", StringComparison.OrdinalIgnoreCase))
                    {
                        return "Tier 5 trigger can only PREP regulatory pack, not authorize submission";
                    }
                    break;
            }
        }

        return null;
    }

    private SentinelCaseActionRequestDto? MapTriggerToRequest(
        KrptTriggerDefinition triggerDef,
        KrptTriggerEvent triggerEvent)
    {
        var actionType = ParseActionType(triggerDef.Action);
        if (actionType == null)
        {
            _logger.LogWarning("Unknown action type: {Action}", triggerDef.Action);
            return null;
        }

        // KRPT cannot authorize Tier 5 readiness
        if (actionType == TierActionType.MARK_READY_FOR_SUBMISSION)
        {
            _logger.LogWarning("KRPT attempted to authorize Tier 5 readiness - blocked");
            return null;
        }

        return new SentinelCaseActionRequestDto
        {
            RequestId = $"KRPT-{triggerEvent.EventId}",
            TimestampUtc = triggerEvent.TimestampUtc,
            Actor = new ActorDto
            {
                Type = ActorType.SYSTEM,
                Email = null
            },
            HumanGate = new HumanGateDto
            {
                Required = false,
                Mode = "SINGLE_STEP",
                AllowedActors = new List<string> { "bryan@korenet.cloud" },
                Ack = new HumanGateAckDto { Present = false }
            },
            Case = new CaseDto
            {
                KoreId = triggerEvent.KoreId,
                CorrelationId = triggerEvent.CorrelationId,
                Uetr = triggerEvent.Uetr,
                Bank = triggerEvent.Bank,
                SwiftBic = triggerEvent.SwiftBic,
                Channel = triggerEvent.Channel,
                Amount = triggerEvent.Amount,
                Currency = triggerEvent.Currency,
                ValueDate = triggerEvent.ValueDate,
                PostedAtUtc = triggerEvent.PostedAtUtc,
                LedgerHashSha256 = triggerEvent.LedgerHashSha256,
                PostingReference = triggerEvent.PostingReference,
                AckStatus = triggerEvent.AckStatus,
                AckTypesSeen = triggerEvent.AckTypesSeen,
                CurrentTier = triggerEvent.CurrentTier ?? 0,
                CurrentState = triggerEvent.CurrentState ?? SentinelState.CASE_OPEN,
                RiskFlags = triggerEvent.RiskFlags,
                LastResponseClassification = triggerEvent.LastResponseClassification
            },
            Action = new ActionDto
            {
                Type = actionType.Value,
                TargetTier = triggerDef.TargetTier,
                Reason = $"KRPT trigger: {triggerDef.Event} - {triggerDef.Description}",
                Evidence = new EvidenceDto
                {
                    AbsenceOfAckProof = triggerEvent.AbsenceOfAckProof ?? $"KRPT:{triggerEvent.EventType}:{triggerEvent.EventId}",
                    UvEventChain = triggerEvent.UvEventChain,
                    LickSignatureHash = triggerEvent.LickSignatureHash,
                    Attachments = new List<AttachmentDto>()
                }
            },
            Options = new OptionsDto
            {
                DryRun = false,
                GenerateDocuments = true,
                Notify = true
            }
        };
    }

    private static TierActionType? ParseActionType(string action)
    {
        return action.ToUpperInvariant() switch
        {
            "ENTER_TIER" => TierActionType.ENTER_TIER,
            "CLOSE_CASE" => TierActionType.CLOSE_CASE,
            "PREP_TIER5_REGULATORY_PACK" => TierActionType.PREP_TIER5_REGULATORY_PACK,
            "MARK_READY_FOR_SUBMISSION" => TierActionType.MARK_READY_FOR_SUBMISSION,
            "ABORT_AND_ROLLBACK" => TierActionType.ABORT_AND_ROLLBACK,
            _ => null
        };
    }
}

/// <summary>
/// KRPT trigger event from external system.
/// </summary>
public sealed class KrptTriggerEvent
{
    public string EventId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public DateTimeOffset TimestampUtc { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string Bank { get; set; } = string.Empty;
    public string? SwiftBic { get; set; }
    public string Channel { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateOnly ValueDate { get; set; }
    public DateTimeOffset PostedAtUtc { get; set; }
    public string LedgerHashSha256 { get; set; } = string.Empty;
    public string? PostingReference { get; set; }
    public AckStatus AckStatus { get; set; }
    public List<string> AckTypesSeen { get; set; } = new();
    public int? CurrentTier { get; set; }
    public SentinelState? CurrentState { get; set; }
    public List<string> RiskFlags { get; set; } = new();
    public ResponseClassification? LastResponseClassification { get; set; }
    public string? AbsenceOfAckProof { get; set; }
    public string? UvEventChain { get; set; }
    public string? LickSignatureHash { get; set; }
}

/// <summary>
/// Result of KRPT trigger processing.
/// </summary>
public sealed class KrptTriggerResult
{
    public bool IsSuccess { get; private init; }
    public bool IsRejected { get; private init; }
    public bool IsNoAction { get; private init; }
    public string? Message { get; private init; }
    public List<string> Errors { get; private init; } = new();
    public SentinelCaseActionResponseDto? Response { get; private init; }

    private KrptTriggerResult() { }

    public static KrptTriggerResult Success(SentinelCaseActionResponseDto response)
    {
        return new KrptTriggerResult
        {
            IsSuccess = true,
            Response = response
        };
    }

    public static KrptTriggerResult Rejected(string reason)
    {
        return new KrptTriggerResult
        {
            IsRejected = true,
            Message = reason,
            Errors = new List<string> { reason }
        };
    }

    public static KrptTriggerResult Failed(List<string> errors)
    {
        return new KrptTriggerResult
        {
            IsSuccess = false,
            Errors = errors
        };
    }

    public static KrptTriggerResult NoAction(string reason)
    {
        return new KrptTriggerResult
        {
            IsNoAction = true,
            Message = reason
        };
    }
}

using System.Text.Json;
using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using KoreNet.Sentinel.Contracts.Validation;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Config;
using Fabric.Data.Data;
using Sentinel.Escalation.Module.Data.Entities;
using Sentinel.Escalation.Module.StateMachine;
using System.Security.Cryptography;

namespace Sentinel.Escalation.Module.Services;

/// <summary>
/// Core workflow service for Sentinel Escalation.
/// Handles all case actions with validation, state transitions, and event logging.
/// </summary>
public sealed class SentinelWorkflowService
{
    private readonly ILogger<SentinelWorkflowService> _logger;
    private readonly FabricDbContext _dbContext;
    private readonly SentinelStateMachine _stateMachine;
    private readonly SlaResolutionService _slaService;
    private readonly SentinelDocumentService _documentService;
    private readonly SentinelConfigBundle _config;
    private readonly IValidator<SentinelCaseActionRequestDto> _validator;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false
    };

    public SentinelWorkflowService(
        ILogger<SentinelWorkflowService> logger,
        FabricDbContext dbContext,
        SentinelStateMachine stateMachine,
        SlaResolutionService slaService,
        SentinelDocumentService documentService,
        SentinelConfigBundle config,
        IValidator<SentinelCaseActionRequestDto> validator)
    {
        _logger = logger;
        _dbContext = dbContext;
        _stateMachine = stateMachine;
        _slaService = slaService;
        _documentService = documentService;
        _config = config;
        _validator = validator;
    }

    /// <summary>
    /// Process a case action request.
    /// </summary>
    public async Task<SentinelCaseActionResponseDto> ProcessActionAsync(
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken = default)
    {
        var response = new SentinelCaseActionResponseDto
        {
            Ok = false,
            Events = new List<EventDto>(),
            Errors = new List<string>()
        };

        try
        {
            // Validate request
            var validationResult = await _validator.ValidateAsync(request, cancellationToken);
            if (!validationResult.IsValid)
            {
                response.Errors.AddRange(validationResult.Errors.Select(e => e.ErrorMessage));
                _logger.LogWarning("Validation failed for request {RequestId}: {Errors}",
                    request.RequestId, string.Join(", ", response.Errors));
                return response;
            }

            // Check for idempotency - if request_id already processed, return existing result
            var existingEvent = await _dbContext.SentinelEscalationEvents
                .FirstOrDefaultAsync(e => e.RequestId == request.RequestId, cancellationToken);
            
            if (existingEvent != null)
            {
                _logger.LogInformation("Request {RequestId} already processed, returning idempotent response",
                    request.RequestId);
                return await BuildIdempotentResponseAsync(existingEvent, cancellationToken);
            }

            // Process based on action type
            return request.Action.Type switch
            {
                TierActionType.ENTER_TIER => await ProcessEnterTierAsync(request, cancellationToken),
                TierActionType.CLOSE_CASE => await ProcessCloseCaseAsync(request, cancellationToken),
                TierActionType.PREP_TIER5_REGULATORY_PACK => await ProcessPrepTier5Async(request, cancellationToken),
                TierActionType.MARK_READY_FOR_SUBMISSION => await ProcessMarkReadyAsync(request, cancellationToken),
                TierActionType.ABORT_AND_ROLLBACK => await ProcessAbortAsync(request, cancellationToken),
                _ => throw new InvalidOperationException($"Unknown action type: {request.Action.Type}")
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing action {RequestId}", request.RequestId);
            response.Errors.Add($"Internal error: {ex.Message}");
            return response;
        }
    }

    private async Task<SentinelCaseActionResponseDto> ProcessEnterTierAsync(
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        var response = new SentinelCaseActionResponseDto
        {
            Ok = false,
            Events = new List<EventDto>(),
            Errors = new List<string>()
        };

        var targetTier = request.Action.TargetTier ?? 0;
        var targetState = SentinelStateMachine.GetStateForTier(targetTier);

        // Get or create case
        var caseEntity = await GetOrCreateCaseAsync(request, cancellationToken);
        var previousState = caseEntity.CurrentState;

        // Validate state transition
        if (!_stateMachine.CanTransition(caseEntity.CurrentState, targetState))
        {
            response.Errors.Add($"Invalid state transition from {caseEntity.CurrentState} to {targetState}");
            return response;
        }

        // Validate monotonic escalation. A case still in CASE_OPEN has not entered any tier,
        // so its CurrentTier of 0 means "none yet" rather than "in tier 0".
        var effectiveCurrentTier = caseEntity.CurrentState == SentinelState.CASE_OPEN
            ? -1
            : caseEntity.CurrentTier;

        if (!_stateMachine.ValidateMonotonicEscalation(
            effectiveCurrentTier,
            targetTier, 
            request.Action.Reason?.Contains("retry", StringComparison.OrdinalIgnoreCase) == true))
        {
            response.Errors.Add($"Monotonic escalation violation: cannot go from tier {effectiveCurrentTier} to tier {targetTier}");
            return response;
        }

        // Update case state
        var now = DateTimeOffset.UtcNow;
        caseEntity.CurrentTier = targetTier;
        caseEntity.CurrentState = targetState;
        caseEntity.TierEnteredAtUtc = now;
        caseEntity.UpdatedAtUtc = now;

        // Resolve SLA and compute deadline
        var slaProfile = _slaService.ResolveSlaProfile(
            caseEntity.SwiftBic,
            null, // country not stored separately
            caseEntity.Bank);
        caseEntity.SlaProfile = slaProfile.ProfileName;
        caseEntity.SlaDeadlineAtUtc = _slaService.ComputeDeadline(slaProfile, targetTier, now);

        // Update evidence if provided
        if (request.Action.Evidence != null)
        {
            caseEntity.LastEvidenceJson = JsonSerializer.Serialize(request.Action.Evidence, JsonOptions);
        }

        // Determine next action
        caseEntity.NextAction = DetermineNextAction(targetTier, targetState);

        // Generate documents if required and not dry run
        string? artifactUri = null;
        string? artifactHash = null;
        string? hashManifestUri = null;

        // Negating a bool? yields null when Options is unset, and null == true is false, so the
        // previous `!request.Options?.DryRun == true` suppressed document generation entirely
        // whenever Options was omitted.
        if (request.Options?.DryRun != true && request.Options?.GenerateDocuments != false)
        {
            var docResult = await GenerateDocumentForTierAsync(caseEntity, targetTier, request, cancellationToken);
            if (docResult != null)
            {
                artifactUri = docResult.ArtifactUri;
                artifactHash = docResult.ArtifactHash;
                hashManifestUri = docResult.HashManifestUri;

                // Add to evidence pack URIs
                var evidenceUris = JsonSerializer.Deserialize<List<string>>(caseEntity.EvidencePackUrisJson) ?? new List<string>();
                if (!string.IsNullOrEmpty(artifactUri))
                {
                    evidenceUris.Add(artifactUri);
                    caseEntity.EvidencePackUrisJson = JsonSerializer.Serialize(evidenceUris);
                }
                if (!string.IsNullOrEmpty(hashManifestUri))
                {
                    caseEntity.AuditHashManifestUri = hashManifestUri;
                }
            }
        }

        // Create SLA timer
        await CreateSlaTimerAsync(caseEntity, targetTier, cancellationToken);

        // Create event
        var eventEntity = CreateEvent(request, caseEntity, previousState, targetState,
            "TIER_ENTERED", $"Entered tier {targetTier}",
            artifactUri, artifactHash, hashManifestUri);

        _dbContext.SentinelEscalationEvents.Add(eventEntity);
        await _dbContext.SaveChangesAsync(cancellationToken);

        response.Ok = true;
        response.Case = MapToDto(caseEntity);
        response.Events.Add(MapEventToDto(eventEntity));

        _logger.LogInformation("Case {KoreId} entered tier {Tier} (state: {State})",
            caseEntity.KoreId, targetTier, targetState);

        return response;
    }

    private async Task<SentinelCaseActionResponseDto> ProcessCloseCaseAsync(
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        var response = new SentinelCaseActionResponseDto
        {
            Ok = false,
            Events = new List<EventDto>(),
            Errors = new List<string>()
        };

        var caseEntity = await _dbContext.SentinelCases
            .FirstOrDefaultAsync(c => c.KoreId == request.Case.KoreId, cancellationToken);

        if (caseEntity == null)
        {
            response.Errors.Add($"Case not found: {request.Case.KoreId}");
            return response;
        }

        if (caseEntity.IsTerminal)
        {
            response.Errors.Add($"Case {request.Case.KoreId} is already in terminal state {caseEntity.CurrentState}");
            return response;
        }

        var previousState = caseEntity.CurrentState;

        // Determine closure state based on ack status
        var closureState = request.Case.AckStatus switch
        {
            AckStatus.ACK_RECEIVED => SentinelState.CLOSED_ACK_RECEIVED,
            _ when request.Case.LastResponseClassification == ResponseClassification.WRITTEN_REFUSAL 
                => SentinelState.CLOSED_WRITTEN_POSITION,
            _ => SentinelState.CLOSED_REMEDIATED
        };

        // Validate transition
        if (!_stateMachine.CanTransition(caseEntity.CurrentState, closureState))
        {
            response.Errors.Add($"Invalid state transition from {caseEntity.CurrentState} to {closureState}");
            return response;
        }

        // Update case
        var now = DateTimeOffset.UtcNow;
        caseEntity.CurrentState = closureState;
        caseEntity.IsTerminal = true;
        caseEntity.ClosedAtUtc = now;
        caseEntity.ClosureReason = request.Action.Reason;
        caseEntity.UpdatedAtUtc = now;
        caseEntity.NextAction = "NONE - Case closed";

        if (request.Case.AckStatus != default)
        {
            caseEntity.AckStatus = request.Case.AckStatus;
        }

        // Cancel pending timers
        await CancelPendingTimersAsync(caseEntity.Id, "Case closed", cancellationToken);

        // Create event
        var eventEntity = CreateEvent(request, caseEntity, previousState, closureState,
            "CASE_CLOSED", $"Case closed: {closureState}",
            null, null, null);

        _dbContext.SentinelEscalationEvents.Add(eventEntity);
        await _dbContext.SaveChangesAsync(cancellationToken);

        response.Ok = true;
        response.Case = MapToDto(caseEntity);
        response.Events.Add(MapEventToDto(eventEntity));

        _logger.LogInformation("Case {KoreId} closed with state {State}", caseEntity.KoreId, closureState);

        return response;
    }

    private async Task<SentinelCaseActionResponseDto> ProcessPrepTier5Async(
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        var response = new SentinelCaseActionResponseDto
        {
            Ok = false,
            Events = new List<EventDto>(),
            Errors = new List<string>()
        };

        var caseEntity = await _dbContext.SentinelCases
            .FirstOrDefaultAsync(c => c.KoreId == request.Case.KoreId, cancellationToken);

        if (caseEntity == null)
        {
            response.Errors.Add($"Case not found: {request.Case.KoreId}");
            return response;
        }

        // Validate current tier is 4 or 5
        if (caseEntity.CurrentTier != 4 && caseEntity.CurrentTier != 5)
        {
            response.Errors.Add($"PREP_TIER5_REGULATORY_PACK only allowed when current tier is 4 or 5, current: {caseEntity.CurrentTier}");
            return response;
        }

        var previousState = caseEntity.CurrentState;
        var targetState = SentinelState.TIER_5_REGULATORY_READY_DRAFT;

        // If already at tier 5, just generate the pack
        if (caseEntity.CurrentTier == 5 && caseEntity.CurrentState == SentinelState.TIER_5_REGULATORY_READY_DRAFT)
        {
            // Generate regulatory readiness pack
            var docResult = await _documentService.GenerateRegulatoryReadinessPackAsync(
                caseEntity, request, cancellationToken);

            var eventEntity = CreateEvent(request, caseEntity, previousState, targetState,
                "REGULATORY_PACK_GENERATED", "Regulatory readiness pack generated (PREP ONLY)",
                docResult?.ArtifactUri, docResult?.ArtifactHash, docResult?.HashManifestUri);

            _dbContext.SentinelEscalationEvents.Add(eventEntity);
            await _dbContext.SaveChangesAsync(cancellationToken);

            response.Ok = true;
            response.Case = MapToDto(caseEntity);
            response.Events.Add(MapEventToDto(eventEntity));

            return response;
        }

        // Transition to tier 5
        if (!_stateMachine.CanTransition(caseEntity.CurrentState, targetState))
        {
            response.Errors.Add($"Invalid state transition from {caseEntity.CurrentState} to {targetState}");
            return response;
        }

        var now = DateTimeOffset.UtcNow;
        caseEntity.CurrentTier = 5;
        caseEntity.CurrentState = targetState;
        caseEntity.TierEnteredAtUtc = now;
        caseEntity.UpdatedAtUtc = now;
        caseEntity.NextAction = "AWAIT_HUMAN_GATE - Bryan approval required for READY_FOR_SUBMISSION";

        // Generate regulatory readiness pack
        var packResult = await _documentService.GenerateRegulatoryReadinessPackAsync(
            caseEntity, request, cancellationToken);

        var evt = CreateEvent(request, caseEntity, previousState, targetState,
            "TIER5_PREP_COMPLETE", "Tier 5 regulatory pack prepared (PREP ONLY - not submitted)",
            packResult?.ArtifactUri, packResult?.ArtifactHash, packResult?.HashManifestUri);

        _dbContext.SentinelEscalationEvents.Add(evt);
        await _dbContext.SaveChangesAsync(cancellationToken);

        response.Ok = true;
        response.Case = MapToDto(caseEntity);
        response.Events.Add(MapEventToDto(evt));

        _logger.LogInformation("Case {KoreId} tier 5 regulatory pack prepared (PREP ONLY)", caseEntity.KoreId);

        return response;
    }

    private async Task<SentinelCaseActionResponseDto> ProcessMarkReadyAsync(
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        var response = new SentinelCaseActionResponseDto
        {
            Ok = false,
            Events = new List<EventDto>(),
            Errors = new List<string>()
        };

        // Bryan-only validation is done by FluentValidation
        var caseEntity = await _dbContext.SentinelCases
            .FirstOrDefaultAsync(c => c.KoreId == request.Case.KoreId, cancellationToken);

        if (caseEntity == null)
        {
            response.Errors.Add($"Case not found: {request.Case.KoreId}");
            return response;
        }

        if (caseEntity.CurrentState != SentinelState.TIER_5_REGULATORY_READY_DRAFT)
        {
            response.Errors.Add($"MARK_READY_FOR_SUBMISSION only allowed when state is TIER_5_REGULATORY_READY_DRAFT, current: {caseEntity.CurrentState}");
            return response;
        }

        var previousState = caseEntity.CurrentState;
        var targetState = SentinelState.READY_FOR_SUBMISSION;

        if (!_stateMachine.CanTransition(caseEntity.CurrentState, targetState))
        {
            response.Errors.Add($"Invalid state transition from {caseEntity.CurrentState} to {targetState}");
            return response;
        }

        var now = DateTimeOffset.UtcNow;
        caseEntity.CurrentState = targetState;
        caseEntity.UpdatedAtUtc = now;
        caseEntity.NextAction = "READY_FOR_SUBMISSION - Regulatory pack ready for external submission";

        var eventEntity = CreateEvent(request, caseEntity, previousState, targetState,
            "MARKED_READY_FOR_SUBMISSION", "Case marked ready for regulatory submission (Bryan human gate acknowledged)",
            null, null, null);
        eventEntity.HumanGateRequired = true;
        eventEntity.HumanGateAcknowledged = true;
        eventEntity.HumanGateAcknowledger = request.HumanGate.Ack.Actor;

        _dbContext.SentinelEscalationEvents.Add(eventEntity);
        await _dbContext.SaveChangesAsync(cancellationToken);

        response.Ok = true;
        response.Case = MapToDto(caseEntity);
        response.Events.Add(MapEventToDto(eventEntity));

        _logger.LogInformation("Case {KoreId} marked READY_FOR_SUBMISSION by {Actor}",
            caseEntity.KoreId, request.Actor.Email);

        return response;
    }

    private async Task<SentinelCaseActionResponseDto> ProcessAbortAsync(
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        var response = new SentinelCaseActionResponseDto
        {
            Ok = false,
            Events = new List<EventDto>(),
            Errors = new List<string>()
        };

        // Bryan-only validation is done by FluentValidation
        var caseEntity = await _dbContext.SentinelCases
            .FirstOrDefaultAsync(c => c.KoreId == request.Case.KoreId, cancellationToken);

        if (caseEntity == null)
        {
            response.Errors.Add($"Case not found: {request.Case.KoreId}");
            return response;
        }

        if (caseEntity.IsTerminal)
        {
            response.Errors.Add($"Case {request.Case.KoreId} is already in terminal state {caseEntity.CurrentState}");
            return response;
        }

        var previousState = caseEntity.CurrentState;
        var targetState = SentinelState.ABORTED_ROLLBACK;

        if (!_stateMachine.CanTransition(caseEntity.CurrentState, targetState))
        {
            response.Errors.Add($"Invalid state transition from {caseEntity.CurrentState} to {targetState}");
            return response;
        }

        var now = DateTimeOffset.UtcNow;
        caseEntity.CurrentState = targetState;
        caseEntity.IsTerminal = true;
        caseEntity.ClosedAtUtc = now;
        caseEntity.ClosureReason = $"ABORTED by {request.Actor.Email}: {request.Action.Reason}";
        caseEntity.UpdatedAtUtc = now;
        caseEntity.NextAction = "NONE - Case aborted";

        // Cancel pending timers
        await CancelPendingTimersAsync(caseEntity.Id, "Case aborted", cancellationToken);

        var eventEntity = CreateEvent(request, caseEntity, previousState, targetState,
            "ABORTED_AND_ROLLED_BACK", $"Case aborted by Bryan human gate: {request.Action.Reason}",
            null, null, null);
        eventEntity.HumanGateRequired = true;
        eventEntity.HumanGateAcknowledged = true;
        eventEntity.HumanGateAcknowledger = request.HumanGate.Ack.Actor;
        eventEntity.Severity = "SEV-1";

        _dbContext.SentinelEscalationEvents.Add(eventEntity);
        await _dbContext.SaveChangesAsync(cancellationToken);

        response.Ok = true;
        response.Case = MapToDto(caseEntity);
        response.Events.Add(MapEventToDto(eventEntity));

        _logger.LogWarning("Case {KoreId} ABORTED by {Actor}: {Reason}",
            caseEntity.KoreId, request.Actor.Email, request.Action.Reason);

        return response;
    }

    private async Task<SentinelCaseEntity> GetOrCreateCaseAsync(
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        var existing = await _dbContext.SentinelCases
            .FirstOrDefaultAsync(c => c.KoreId == request.Case.KoreId, cancellationToken);

        if (existing != null)
        {
            return existing;
        }

        var now = DateTimeOffset.UtcNow;
        var newCase = new SentinelCaseEntity
        {
            Id = Guid.NewGuid(),
            KoreId = request.Case.KoreId,
            CorrelationId = request.Case.CorrelationId,
            Uetr = request.Case.Uetr,
            Bank = request.Case.Bank,
            SwiftBic = request.Case.SwiftBic,
            Channel = request.Case.Channel,
            Amount = request.Case.Amount,
            Currency = request.Case.Currency,
            ValueDate = request.Case.ValueDate,
            PostedAtUtc = request.Case.PostedAtUtc,
            LedgerHashSha256 = request.Case.LedgerHashSha256,
            PostingReference = request.Case.PostingReference,
            AckStatus = request.Case.AckStatus,
            AckTypesSeenJson = JsonSerializer.Serialize(request.Case.AckTypesSeen),
            CurrentTier = request.Case.CurrentTier,
            // Honour the caller-reported state. Forcing CASE_OPEN here while keeping the
            // reported CurrentTier produced an inconsistent case (e.g. tier 1 in CASE_OPEN),
            // which then failed both the state-transition and monotonic-tier checks.
            CurrentState = request.Case.CurrentState,
            RiskFlagsJson = JsonSerializer.Serialize(request.Case.RiskFlags),
            LastResponseClassification = request.Case.LastResponseClassification,
            Materiality = DetermineMateriality(request.Case.Amount, request.Case.Currency),
            TierEnteredAtUtc = now,
            CreatedAtUtc = now,
            UpdatedAtUtc = now,
            IsTerminal = false
        };

        _dbContext.SentinelCases.Add(newCase);
        return newCase;
    }

    private async Task<DocumentGenerationResult?> GenerateDocumentForTierAsync(
        SentinelCaseEntity caseEntity,
        int tier,
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        return tier switch
        {
            1 => await _documentService.GenerateTechnicalInquiryPackAsync(caseEntity, request, cancellationToken),
            2 => await _documentService.GenerateOpsEvidencePackAsync(caseEntity, request, cancellationToken),
            3 => await _documentService.GenerateComplianceNoticeAsync(caseEntity, request, cancellationToken),
            4 => await _documentService.GenerateExecutiveBriefAsync(caseEntity, request, cancellationToken),
            5 => await _documentService.GenerateRegulatoryReadinessPackAsync(caseEntity, request, cancellationToken),
            _ => null
        };
    }

    private async Task CreateSlaTimerAsync(
        SentinelCaseEntity caseEntity,
        int tier,
        CancellationToken cancellationToken)
    {
        // Cancel existing timers for this case
        await CancelPendingTimersAsync(caseEntity.Id, "New tier entered", cancellationToken);

        // Create new SLA breach timer
        var timer = new SentinelTimerEntity
        {
            Id = Guid.NewGuid(),
            CaseId = caseEntity.Id,
            KoreId = caseEntity.KoreId,
            TimerType = SentinelTimerTypes.SLA_BREACH,
            Tier = tier,
            DueAtUtc = caseEntity.SlaDeadlineAtUtc,
            CreatedAtUtc = DateTimeOffset.UtcNow,
            IsProcessed = false,
            IsCancelled = false
        };

        _dbContext.SentinelTimers.Add(timer);
    }

    private async Task CancelPendingTimersAsync(
        Guid caseId,
        string reason,
        CancellationToken cancellationToken)
    {
        var pendingTimers = await _dbContext.SentinelTimers
            .Where(t => t.CaseId == caseId && !t.IsProcessed && !t.IsCancelled)
            .ToListAsync(cancellationToken);

        var now = DateTimeOffset.UtcNow;
        foreach (var timer in pendingTimers)
        {
            timer.IsCancelled = true;
            timer.CancelledAtUtc = now;
            timer.CancellationReason = reason;
        }
    }

    private SentinelEscalationEventEntity CreateEvent(
        SentinelCaseActionRequestDto request,
        SentinelCaseEntity caseEntity,
        SentinelState previousState,
        SentinelState newState,
        string action,
        string outcome,
        string? artifactUri,
        string? artifactHash,
        string? hashManifestUri)
    {
        return new SentinelEscalationEventEntity
        {
            Id = Guid.NewGuid(),
            EventId = $"EVT-{Guid.NewGuid():N}",
            CaseId = caseEntity.Id,
            KoreId = caseEntity.KoreId,
            CorrelationId = request.Case.CorrelationId,
            RequestId = request.RequestId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Tier = caseEntity.CurrentTier,
            PreviousState = previousState,
            NewState = newState,
            Action = action,
            Outcome = outcome,
            Reason = request.Action.Reason,
            ActorType = request.Actor.Type,
            ActorEmail = request.Actor.Email,
            HumanGateRequired = request.HumanGate.Required,
            HumanGateAcknowledged = request.HumanGate.Ack.Present,
            HumanGateAcknowledger = request.HumanGate.Ack.Actor,
            ArtifactUri = artifactUri,
            ArtifactHash = artifactHash,
            HashManifestUri = hashManifestUri,
            EvidenceJson = request.Action.Evidence != null 
                ? JsonSerializer.Serialize(request.Action.Evidence, JsonOptions) 
                : null,
            RequestPayloadJson = JsonSerializer.Serialize(request, JsonOptions),
            IsDryRun = request.Options?.DryRun ?? false
        };
    }

    private async Task<SentinelCaseActionResponseDto> BuildIdempotentResponseAsync(
        SentinelEscalationEventEntity existingEvent,
        CancellationToken cancellationToken)
    {
        var caseEntity = await _dbContext.SentinelCases
            .FirstOrDefaultAsync(c => c.Id == existingEvent.CaseId, cancellationToken);

        return new SentinelCaseActionResponseDto
        {
            Ok = true,
            Case = caseEntity != null ? MapToDto(caseEntity) : null,
            Events = new List<EventDto> { MapEventToDto(existingEvent) },
            Errors = new List<string>()
        };
    }

    private static string DetermineNextAction(int tier, SentinelState state)
    {
        return tier switch
        {
            0 => "MONITOR - Await ACK or SLA breach",
            1 => "FOLLOW_UP - Technical inquiry sent, await response",
            2 => "ESCALATE_OPS - Ops evidence compiled, await classification",
            3 => "COMPLIANCE_REVIEW - Compliance notice sent, await written position",
            4 => "EXECUTIVE_REVIEW - Executive brief sent, await intervention",
            5 => "AWAIT_HUMAN_GATE - Bryan approval required for READY_FOR_SUBMISSION",
            _ => "UNKNOWN"
        };
    }

    private static Materiality DetermineMateriality(decimal amount, string currency)
    {
        // Simple materiality determination based on amount
        // In production, this would consider currency conversion rates
        var threshold = currency.ToUpperInvariant() switch
        {
            "USD" or "EUR" or "GBP" => 100000m,
            "ZAR" => 1000000m,
            _ => 100000m
        };

        if (amount >= threshold * 10)
            return Materiality.HIGH;
        if (amount >= threshold)
            return Materiality.MEDIUM;
        return Materiality.LOW;
    }

    private static SentinelCaseDto MapToDto(SentinelCaseEntity entity)
    {
        return new SentinelCaseDto
        {
            KoreId = entity.KoreId,
            State = entity.CurrentState,
            Tier = entity.CurrentTier,
            TierEnteredAtUtc = entity.TierEnteredAtUtc,
            SlaDeadlineAtUtc = entity.SlaDeadlineAtUtc,
            NextAction = entity.NextAction,
            Owner = entity.Owner,
            EvidencePackUris = JsonSerializer.Deserialize<List<string>>(entity.EvidencePackUrisJson) ?? new List<string>(),
            AuditHashManifestUri = entity.AuditHashManifestUri
        };
    }

    private static EventDto MapEventToDto(SentinelEscalationEventEntity entity)
    {
        return new EventDto
        {
            EventId = entity.EventId,
            TimestampUtc = entity.TimestampUtc,
            Tier = entity.Tier,
            Action = entity.Action,
            Outcome = entity.Outcome,
            ArtifactUri = entity.ArtifactUri,
            Hash = entity.ArtifactHash
        };
    }
}

using Fabric.Data.Data;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Entities.Teams;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Teams.Services;

/// <summary>
/// Universal Microsoft 365 approval engine — authoritative workflow and
/// approval state for Copilot/Teams approval requests raised by fleet agents.
///
/// Guarantees:
///  - decisions are only recorded through authenticated channels (delegated
///    Entra identity verified upstream, card token verified by the caller);
///  - separation of duties: requesters can never decide their own request;
///  - four-eyes: when required, at least two distinct actors must approve;
///  - idempotent create (dedup key) and idempotent decision replay;
///  - hash-chained audit events for cryptographic verifiability;
///  - durable state — workflows survive chat closures and restarts.
/// </summary>
public sealed class M365ApprovalService : IM365ApprovalService
{
    public const int DecisionApprove = 1;
    public const int DecisionReject = 2;
    public const int DecisionRequestChanges = 3;

    internal const string CardActionName = "m365-decision";
    private static readonly HashSet<string> ValidEnvironments =
        new(StringComparer.OrdinalIgnoreCase) { "DEVELOPMENT", "STAGING", "UAT", "PRODUCTION" };

    private readonly FabricDbContext _database;
    private readonly ITeamsClient _teamsClient;
    private readonly IAdaptiveCardFactory _cardFactory;
    private readonly ICardTokenSigner _cardTokenSigner;
    private readonly ILogger<M365ApprovalService> _logger;
    private readonly string _teamId;
    private readonly string _channelId;
    private readonly int _defaultExpiryMinutes;
    private readonly byte[] _resumeSecret;

    public M365ApprovalService(
        FabricDbContext database,
        ITeamsClient teamsClient,
        IAdaptiveCardFactory cardFactory,
        ICardTokenSigner cardTokenSigner,
        IOptions<TeamsOptions> options,
        IConfiguration configuration,
        ILogger<M365ApprovalService> logger)
    {
        _database = database;
        _teamsClient = teamsClient;
        _cardFactory = cardFactory;
        _cardTokenSigner = cardTokenSigner;
        _logger = logger;
        var opts = options.Value;
        _teamId = configuration["Teams:M365Approvals:TeamId"] ?? opts.Graph?.TeamId ?? string.Empty;
        _channelId = configuration["Teams:M365Approvals:ChannelId"]
            ?? opts.ChannelRouting?.OpsChannelId ?? string.Empty;
        _defaultExpiryMinutes = int.TryParse(configuration["Teams:M365Approvals:DefaultExpiryMinutes"], out var minutes)
            && minutes > 0 ? minutes : 24 * 60;
        var resumeSecret = configuration["Teams:M365Approvals:ResumeSecret"]
            ?? configuration["Teams:CardSecurity:HmacSecret"] ?? string.Empty;
        _resumeSecret = Encoding.UTF8.GetBytes(resumeSecret);
    }

    /// <inheritdoc />
    public async Task<M365ApprovalRequestDto> CreateAsync(
        M365ApprovalRequestSpec spec, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(spec);
        ValidateSpec(spec);
        var correlationId = spec.CorrelationId != Guid.Empty ? spec.CorrelationId : Guid.NewGuid();
        var requestHash = ComputeRequestHash(spec);
        var dedupKey = string.IsNullOrWhiteSpace(spec.DedupKey)
            ? $"auto-{requestHash}"
            : spec.DedupKey.Trim();

        await using var transaction = await _database.Database.BeginTransactionAsync(cancellationToken);
        await AcquireAdvisoryLockAsync(dedupKey, cancellationToken);

        var existing = await _database.TeamsM365Requests.AsNoTracking()
            .SingleOrDefaultAsync(r => r.DedupKey == dedupKey, cancellationToken);
        if (existing is not null)
        {
            if (!string.Equals(existing.RequestHash, requestHash, StringComparison.Ordinal))
                throw new InvalidOperationException(
                    $"Approval dedup key '{dedupKey}' was already used with different parameters");
            await transaction.CommitAsync(cancellationToken);
            return await ToDtoAsync(existing.Id, cancellationToken)
                ?? throw new InvalidOperationException("Approval request vanished during replay");
        }

        var requestId = Guid.NewGuid();
        var now = DateTime.UtcNow;
        var entity = new TeamsM365ApprovalRequestEntity
        {
            Id = requestId,
            Reference = await NextReferenceAsync(now, cancellationToken),
            DedupKey = dedupKey,
            Title = spec.Title.Trim(),
            Details = spec.Details?.Trim(),
            ConfigurationId = spec.ConfigurationId.Trim(),
            ConfigurationSha256 = NormalizeSha256(spec.ConfigurationSha256),
            Environment = spec.Environment.Trim().ToUpperInvariant(),
            ApprovalType = spec.ApprovalType.Trim(),
            FourEyesRequired = spec.FourEyesRequired,
            RequestingAgentId = spec.RequestingAgentId.Trim(),
            RequestingAgentName = spec.RequestingAgentName?.Trim(),
            RequestedByAadId = spec.RequestedByAadId.Trim(),
            RequestedByDisplayName = spec.RequestedByDisplayName.Trim(),
            ConversationRefJson = spec.Conversation is null ? null : JsonSerializer.Serialize(spec.Conversation),
            SpecJson = JsonSerializer.Serialize(spec),
            CurrentStageIndex = 0,
            Status = M365ApprovalStatusCodes.Pending,
            RequestHash = requestHash,
            CorrelationId = correlationId,
            CausationId = spec.CausationId,
            CreatedAt = now,
            ExpiresAt = now.AddMinutes(spec.ExpiresInMinutes is > 0 ? spec.ExpiresInMinutes.Value : _defaultExpiryMinutes),
        };
        _database.TeamsM365Requests.Add(entity);

        var stages = spec.Stages.Select((stageSpec, index) => new TeamsM365ApprovalStageEntity
        {
            Id = Guid.NewGuid(),
            RequestId = requestId,
            StageIndex = index,
            Name = string.IsNullOrWhiteSpace(stageSpec.Name) ? $"Stage {index + 1}" : stageSpec.Name.Trim(),
            Mode = NormalizeMode(stageSpec.Mode),
            Quorum = EffectiveQuorum(stageSpec),
            ApproversJson = JsonSerializer.Serialize(stageSpec.Approvers),
            ConditionJson = stageSpec.Condition is null ? null : JsonSerializer.Serialize(stageSpec.Condition),
            Status = M365ApprovalStageStatusCodes.Waiting,
        }).ToList();
        _database.TeamsM365Stages.AddRange(stages);

        entity.AuditHeadHash = await AppendAuditAsync(entity, "request.created",
            spec.RequestedByAadId, new
            {
                reference = entity.Reference,
                approvalType = entity.ApprovalType,
                environment = entity.Environment,
                fourEyesRequired = entity.FourEyesRequired,
                stageCount = stages.Count,
                requestHash,
            }, correlationId, cancellationToken);

        ActivateStages(entity, stages, correlationId, cancellationToken);
        MirrorAudit(entity, "M365_APPROVAL_CREATED", spec.RequestedByAadId,
            new { reference = entity.Reference, approvalType = entity.ApprovalType, requestHash });
        await _database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);

        var deliveries = new List<M365ApprovalDeliveryDto>();
        foreach (var stage in stages.Where(s => s.Status == M365ApprovalStageStatusCodes.Active))
            deliveries.Add(await DeliverStageCardAsync(entity, stage, correlationId, cancellationToken));
        if (stages.Any(s => s.TeamsMessageId is not null))
            await _database.SaveChangesAsync(cancellationToken);

        var dto = await ToDtoAsync(requestId, cancellationToken)
            ?? throw new InvalidOperationException("Approval request could not be reloaded");
        dto.Deliveries = deliveries;
        return dto;
    }

    /// <inheritdoc />
    public async Task<M365ApprovalRequestDto?> GetAsync(
        string idOrReference, CancellationToken cancellationToken = default)
    {
        var entity = await FindRequestAsync(idOrReference, tracking: false, cancellationToken);
        return entity is null ? null : await ToDtoAsync(entity.Id, cancellationToken);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<M365ApprovalRequestDto>> ListPendingAsync(
        string? environment = null, CancellationToken cancellationToken = default)
    {
        var query = _database.TeamsM365Requests.AsNoTracking().Where(r => r.Status == M365ApprovalStatusCodes.Pending);
        if (!string.IsNullOrWhiteSpace(environment))
            query = query.Where(r => r.Environment == environment.Trim().ToUpperInvariant());
        var pending = await query.OrderBy(r => r.CreatedAt).Take(200).ToListAsync(cancellationToken);
        var result = new List<M365ApprovalRequestDto>(pending.Count);
        foreach (var request in pending)
        {
            var dto = await ToDtoAsync(request.Id, cancellationToken);
            if (dto is not null) result.Add(dto);
        }
        return result;
    }

    /// <inheritdoc />
    public async Task<M365ApprovalDecisionResult> RecordDecisionAsync(
        Guid requestId,
        string actorAadId,
        string actorDisplayName,
        int decision,
        string? comment,
        Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        if (decision is not (DecisionApprove or DecisionReject or DecisionRequestChanges))
            throw new ArgumentOutOfRangeException(nameof(decision));
        var actor = NormalizeActor(actorAadId);
        var decidedAt = DateTime.UtcNow;
        correlationId = correlationId != Guid.Empty ? correlationId : Guid.NewGuid();

        await using var transaction = await _database.Database.BeginTransactionAsync(cancellationToken);
        var request = await LockRequestAsync(requestId, cancellationToken);
        var stages = await _database.TeamsM365Stages
            .Where(s => s.RequestId == requestId).OrderBy(s => s.StageIndex).ToListAsync(cancellationToken);
        var decisions = await _database.TeamsM365Decisions
            .Where(d => d.RequestId == requestId).ToListAsync(cancellationToken);

        // Idempotent replay — an identical decision by the same actor on an
        // active stage returns the recorded decision rather than double-counting.
        var activeStageIds = stages.Where(s => s.Status == M365ApprovalStageStatusCodes.Active)
            .Select(s => s.Id).ToHashSet();
        var replay = decisions.FirstOrDefault(d => activeStageIds.Contains(d.StageId)
            && string.Equals(d.ActorAadId, actor, StringComparison.OrdinalIgnoreCase));
        if (replay is not null)
        {
            if (replay.Decision != decision || replay.Comment != (comment ?? replay.Comment))
                throw new InvalidOperationException("Conflicting approval decision replay");
            await transaction.CommitAsync(cancellationToken);
            var replayRequest = await ToDtoAsync(requestId, cancellationToken)
                ?? throw new InvalidOperationException("Approval request vanished during replay");
            return new M365ApprovalDecisionResult { Request = replayRequest, Decision = ToDto(replay) };
        }

        // Expiry is persisted before reporting so the terminal state is durable.
        if (request.Status == M365ApprovalStatusCodes.Pending
            && request.ExpiresAt is not null && request.ExpiresAt <= decidedAt)
        {
            request.Status = M365ApprovalStatusCodes.Expired;
            request.CompletedAt = decidedAt;
            request.FinalStatusReason = "Approval deadline reached";
            request.AuditHeadHash = await AppendAuditAsync(request, "request.expired", null,
                new { reference = request.Reference }, correlationId, cancellationToken);
            MirrorAudit(request, "M365_APPROVAL_EXPIRED", null, new { reference = request.Reference });
            await _database.SaveChangesAsync(cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            throw new InvalidOperationException($"Approval {request.Reference} has expired");
        }
        if (request.Status != M365ApprovalStatusCodes.Pending)
            throw new InvalidOperationException(
                $"Approval {request.Reference} is not pending (status: {StatusName(request.Status)})");
        if (string.Equals(request.RequestedByAadId, actor, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Requester cannot decide their own approval request");

        var (stage, approver) = ResolveApproverStage(request, stages, actor);

        var delegatedFor = string.Equals(approver.AadId, actor, StringComparison.OrdinalIgnoreCase)
            ? null : approver.AadId;
        var decisionEntity = new TeamsM365ApprovalDecisionEntity
        {
            Id = Guid.NewGuid(),
            RequestId = requestId,
            StageId = stage.Id,
            ActorAadId = actor,
            ActorDisplayName = actorDisplayName,
            Decision = decision,
            Comment = string.IsNullOrWhiteSpace(comment) ? null : comment.Trim(),
            DelegatedForAadId = delegatedFor,
            DecisionHash = ComputeDecisionHash(requestId, stage.Id, actor, decision, comment, decidedAt),
            DecidedAt = decidedAt,
            CorrelationId = correlationId,
        };
        _database.TeamsM365Decisions.Add(decisionEntity);
        decisions.Add(decisionEntity);

        var eventType = decision switch
        {
            DecisionApprove => "decision.approved",
            DecisionReject => "decision.rejected",
            _ => "decision.changes_requested",
        };
        request.AuditHeadHash = await AppendAuditAsync(request, eventType, actor,
            new
            {
                stageId = stage.Id, stageIndex = stage.StageIndex, decision, delegatedFor,
                decisionHash = decisionEntity.DecisionHash,
            }, correlationId, cancellationToken);

        if (decision == DecisionReject)
        {
            stage.Status = M365ApprovalStageStatusCodes.Rejected;
            stage.CompletedAt = decidedAt;
            CompleteRequest(request, M365ApprovalStatusCodes.Rejected,
                $"Rejected by {actorDisplayName} at stage '{stage.Name}'", decidedAt, correlationId);
        }
        else if (decision == DecisionRequestChanges)
        {
            stage.Status = M365ApprovalStageStatusCodes.ChangesRequested;
            stage.CompletedAt = decidedAt;
            CompleteRequest(request, M365ApprovalStatusCodes.ChangesRequested,
                $"Changes requested by {actorDisplayName} at stage '{stage.Name}'", decidedAt, correlationId);
        }
        else
        {
            var approvedPrincipals = decisions
                .Where(d => d.StageId == stage.Id && d.Decision == DecisionApprove)
                .Select(d => d.DelegatedForAadId ?? d.ActorAadId)
                .Distinct(StringComparer.OrdinalIgnoreCase).Count();
            if (approvedPrincipals >= stage.Quorum)
            {
                stage.Status = M365ApprovalStageStatusCodes.Approved;
                stage.CompletedAt = decidedAt;
                await AdvanceWorkflowAsync(request, stages, decisions, correlationId, cancellationToken);
            }
        }

        MirrorAudit(request, decision switch
        {
            DecisionApprove => "M365_APPROVAL_VOTE_APPROVE",
            DecisionReject => "M365_APPROVAL_VOTE_REJECT",
            _ => "M365_APPROVAL_VOTE_CHANGES_REQUESTED",
        }, actor, new { reference = request.Reference, stage = stage.StageIndex, status = request.Status });
        await _database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);

        // Deliver cards for stages activated by this decision + post a status reply.
        var newDeliveries = new List<M365ApprovalDeliveryDto>();
        foreach (var activated in stages.Where(s =>
            s.Status == M365ApprovalStageStatusCodes.Active && s.TeamsMessageId is null))
        {
            newDeliveries.Add(await DeliverStageCardAsync(request, activated, correlationId,
                cancellationToken, replyToMessageId: stage.TeamsMessageId));
        }
        if (newDeliveries.Count > 0 || request.AuditHeadHash is not null)
            await _database.SaveChangesAsync(cancellationToken);
        if (stage.TeamsMessageId is not null)
            await PostStatusUpdateAsync(request, stage, cancellationToken);

        var dto = await ToDtoAsync(requestId, cancellationToken)
            ?? throw new InvalidOperationException("Approval request vanished after decision");
        return new M365ApprovalDecisionResult
        {
            Request = dto,
            Decision = ToDto(decisionEntity),
            NewDeliveries = newDeliveries,
            WorkflowResumed = dto.Status == M365ApprovalStatusCodes.Approved,
        };
    }

    /// <inheritdoc />
    public async Task<M365ApprovalRequestDto> DelegateAsync(
        string idOrReference,
        string approverAadId,
        string delegateAadId,
        string delegateDisplayName,
        string actorAadId,
        CancellationToken cancellationToken = default)
    {
        var approver = NormalizeActor(approverAadId);
        var delegateId = NormalizeActor(delegateAadId);
        await using var transaction = await _database.Database.BeginTransactionAsync(cancellationToken);
        var request = await LockRequestAsync(idOrReference, cancellationToken);
        if (request.Status != M365ApprovalStatusCodes.Pending)
            throw new InvalidOperationException($"Approval {request.Reference} is not pending");

        var stages = await _database.TeamsM365Stages.Where(s => s.RequestId == request.Id).ToListAsync(cancellationToken);
        var stage = stages.SingleOrDefault(s =>
        {
            var approvers = DeserializeApprovers(s.ApproversJson);
            return s.Status == M365ApprovalStageStatusCodes.Active
                && approvers.Any(a => string.Equals(a.AadId, approver, StringComparison.OrdinalIgnoreCase));
        }) ?? throw new InvalidOperationException($"Approver {approver} is not an active approver on {request.Reference}");

        var correlationId = request.CorrelationId ?? Guid.NewGuid();
        var actor = actorAadId.Trim();
        var isApproverSelf = string.Equals(actor, approver, StringComparison.OrdinalIgnoreCase);
        var isRequester = string.Equals(actor, request.RequestedByAadId, StringComparison.OrdinalIgnoreCase);
        var isAgent = string.Equals(actor, request.RequestingAgentId, StringComparison.OrdinalIgnoreCase);
        if (!isApproverSelf && !isRequester && !isAgent)
            throw new InvalidOperationException("Only the approver, the requester or the requesting agent may delegate");
        if (string.Equals(delegateId, request.RequestedByAadId, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Delegation to the requester violates separation of duties");
        if (string.Equals(delegateId, approver, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("An approver cannot delegate to themselves");

        var approvers = DeserializeApprovers(stage.ApproversJson);
        var approverRef = approvers.Single(a => string.Equals(a.AadId, approver, StringComparison.OrdinalIgnoreCase));
        if (approverRef.Delegates.Count > 0
            && !approverRef.Delegates.Any(d => string.Equals(d, delegateId, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException("Delegate is not on the approver's authorised delegate list");
        if (!approverRef.Delegates.Any(d => string.Equals(d, delegateId, StringComparison.OrdinalIgnoreCase)))
        {
            approverRef.Delegates.Add(delegateId);
            stage.ApproversJson = JsonSerializer.Serialize(approvers);
        }

        request.AuditHeadHash = await AppendAuditAsync(request, "delegation.granted",
            actor, new { stageId = stage.Id, approver, delegateId, delegateDisplayName },
            correlationId, cancellationToken);
        MirrorAudit(request, "M365_APPROVAL_DELEGATED", actor,
            new { reference = request.Reference, stage = stage.StageIndex, delegateId });
        await _database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return await ToDtoAsync(request.Id, cancellationToken)
            ?? throw new InvalidOperationException("Approval request vanished after delegation");
    }

    /// <inheritdoc />
    public Task<M365ApprovalRequestDto> RevokeAsync(
        string idOrReference, string actorAadId, string reason, CancellationToken cancellationToken = default)
        => TransitionTerminalAsync(idOrReference, actorAadId, reason,
            M365ApprovalStatusCodes.Revoked, "request.revoked", "M365_APPROVAL_REVOKED", cancellationToken);

    /// <inheritdoc />
    public Task<M365ApprovalRequestDto> CancelAsync(
        string idOrReference, string actorAadId, string reason, CancellationToken cancellationToken = default)
        => TransitionTerminalAsync(idOrReference, actorAadId, reason,
            M365ApprovalStatusCodes.Cancelled, "request.cancelled", "M365_APPROVAL_CANCELLED", cancellationToken);

    /// <inheritdoc />
    public async Task<int> SweepExpiredAsync(CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var expired = await _database.TeamsM365Requests
            .Where(r => r.Status == M365ApprovalStatusCodes.Pending && r.ExpiresAt <= now)
            .Take(100).ToListAsync(cancellationToken);
        foreach (var request in expired)
        {
            var correlationId = request.CorrelationId ?? Guid.NewGuid();
            request.Status = M365ApprovalStatusCodes.Expired;
            request.CompletedAt = now;
            request.FinalStatusReason = "Approval deadline reached";
            await _database.TeamsM365Stages
                .Where(s => s.RequestId == request.Id && s.Status == M365ApprovalStageStatusCodes.Active)
                .ExecuteUpdateAsync(u => u
                    .SetProperty(s => s.Status, M365ApprovalStageStatusCodes.Expired)
                    .SetProperty(s => s.CompletedAt, now), cancellationToken);
            request.AuditHeadHash = await AppendAuditAsync(request, "request.expired",
                null, new { reference = request.Reference }, correlationId, cancellationToken);
            MirrorAudit(request, "M365_APPROVAL_EXPIRED", null, new { reference = request.Reference });
        }
        await _database.SaveChangesAsync(cancellationToken);
        return expired.Count;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<M365ApprovalAuditEventDto>> GetAuditAsync(
        string idOrReference, CancellationToken cancellationToken = default)
    {
        var request = await FindRequestAsync(idOrReference, tracking: false, cancellationToken)
            ?? throw new InvalidOperationException("Approval request not found");
        var events = await _database.TeamsM365Audit.AsNoTracking()
            .Where(e => e.RequestId == request.Id).OrderBy(e => e.Sequence).ToListAsync(cancellationToken);
        return events.Select(e => new M365ApprovalAuditEventDto
        {
            Id = e.Id, Sequence = e.Sequence, EventType = e.EventType, ActorAadId = e.ActorAadId,
            PayloadJson = e.PayloadJson, PrevHash = e.PrevHash, EventHash = e.EventHash,
            TimestampUtc = e.TimestampUtc, CorrelationId = e.CorrelationId,
        }).ToArray();
    }

    /// <inheritdoc />
    public async Task<bool> VerifyAuditChainAsync(
        string idOrReference, CancellationToken cancellationToken = default)
    {
        var request = await FindRequestAsync(idOrReference, tracking: false, cancellationToken)
            ?? throw new InvalidOperationException("Approval request not found");
        var events = await _database.TeamsM365Audit.AsNoTracking()
            .Where(e => e.RequestId == request.Id).OrderBy(e => e.Sequence).ToListAsync(cancellationToken);
        if (events.Count == 0) return false;
        var expectedPrev = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes($"GENESIS:{request.Id:N}"))).ToLowerInvariant();
        foreach (var entry in events)
        {
            if (!string.Equals(entry.PrevHash, expectedPrev, StringComparison.Ordinal)) return false;
            var computed = ComputeEventHash(request.Id, entry.Sequence, entry.EventType,
                entry.ActorAadId, entry.PayloadJson, entry.TimestampUtc, entry.PrevHash);
            if (!string.Equals(computed, entry.EventHash, StringComparison.Ordinal)) return false;
            expectedPrev = entry.EventHash;
        }
        return string.Equals(expectedPrev, request.AuditHeadHash, StringComparison.Ordinal);
    }

    // ── Workflow internals ────────────────────────────────────────────────────

    private void ValidateSpec(M365ApprovalRequestSpec spec)
    {
        if (string.IsNullOrWhiteSpace(spec.Title) || spec.Title.Length > 256)
            throw new ArgumentException("title is required (max 256 chars)");
        if (string.IsNullOrWhiteSpace(spec.ConfigurationId) || spec.ConfigurationId.Length > 128)
            throw new ArgumentException("configurationId is required (max 128 chars)");
        if (!ValidEnvironments.Contains(spec.Environment.Trim()))
            throw new ArgumentException("environment must be DEVELOPMENT, STAGING, UAT or PRODUCTION");
        var approvalType = spec.ApprovalType?.Trim() ?? string.Empty;
        if (!M365ApprovalTypes.All.Contains(approvalType, StringComparer.OrdinalIgnoreCase))
            throw new ArgumentException($"approvalType must be one of: {string.Join(", ", M365ApprovalTypes.All)}");
        spec.ApprovalType = M365ApprovalTypes.All.Single(t =>
            string.Equals(t, approvalType, StringComparison.OrdinalIgnoreCase));
        if (string.IsNullOrWhiteSpace(spec.RequestingAgentId))
            throw new ArgumentException("requestingAgentId is required");
        if (spec.ConfigurationSha256 is not null)
            spec.ConfigurationSha256 = NormalizeSha256(spec.ConfigurationSha256);
        if (spec.Stages.Count == 0 || spec.Stages.Count > 32)
            throw new ArgumentException("Between 1 and 32 stages are required");

        var isProduction = string.Equals(spec.Environment.Trim(), "PRODUCTION", StringComparison.OrdinalIgnoreCase);
        var governed = M365ApprovalTypes.GovernedCategories.Contains(spec.ApprovalType, StringComparer.Ordinal);
        var fourEyes = spec.FourEyesRequired
            || (isProduction && governed)
            || string.Equals(spec.ApprovalType, M365ApprovalTypes.FourEyes, StringComparison.Ordinal);
        spec.FourEyesRequired = fourEyes;

        static string normalizeActor(string id) => Guid.TryParse(id?.Trim(), out var guid) && guid != Guid.Empty
            ? guid.ToString("D") : throw new ArgumentException("Every approver aadId must be an Entra object UUID");
        var requestedBy = string.IsNullOrWhiteSpace(spec.RequestedByAadId) ? "" : normalizeActor(spec.RequestedByAadId);
        spec.RequestedByAadId = requestedBy;

        var allActors = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var stage in spec.Stages)
        {
            if (stage.Approvers.Count == 0 || stage.Approvers.Count > 64)
                throw new ArgumentException($"Stage '{stage.Name}' requires between 1 and 64 approvers");
            foreach (var approver in stage.Approvers)
            {
                approver.AadId = normalizeActor(approver.AadId);
                approver.Delegates = approver.Delegates
                    .Select(normalizeActor).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
                if (string.Equals(approver.AadId, requestedBy, StringComparison.OrdinalIgnoreCase))
                    throw new ArgumentException("The requester cannot be an approver (separation of duties)");
                allActors.Add(approver.AadId);
            }
            if (fourEyes && spec.Stages.Count == 1 && EffectiveQuorum(stage) < 2)
                throw new ArgumentException("Four-eyes approval requires at least two approvers on the stage");
        }
        if (fourEyes && allActors.Count < 2)
            throw new ArgumentException("Four-eyes approval requires at least two distinct approvers");
        if (fourEyes)
        {
            // Feasibility: no single actor may be able to satisfy every stage alone.
            foreach (var actor in allActors)
            {
                var aloneCanComplete = spec.Stages.All(stage =>
                    stage.Approvers.Any(a => string.Equals(a.AadId, actor, StringComparison.OrdinalIgnoreCase))
                    && EffectiveQuorum(stage) <= 1);
                if (aloneCanComplete)
                    throw new ArgumentException(
                        "Four-eyes approval cannot be completed by a single actor; distribute approvers or raise quorum");
            }
        }
    }

    private static int EffectiveQuorum(M365ApprovalStageSpec stage)
        => NormalizeMode(stage.Mode) switch
        {
            "any" => 1,
            "quorum" => Math.Clamp(stage.Quorum, 1, Math.Max(1, stage.Approvers.Count)),
            _ => Math.Max(1, stage.Approvers.Count),
        };

    private static string NormalizeMode(string? mode)
        => mode?.Trim().ToLowerInvariant() switch
        {
            "any" => "any",
            "quorum" => "quorum",
            _ => "all",
        };

    private (TeamsM365ApprovalStageEntity Stage, M365ApproverRef Approver) ResolveApproverStage(
        TeamsM365ApprovalRequestEntity request,
        List<TeamsM365ApprovalStageEntity> stages,
        string actor)
    {
        foreach (var stage in stages.Where(s => s.Status == M365ApprovalStageStatusCodes.Active))
        {
            var approvers = DeserializeApprovers(stage.ApproversJson);
            var direct = approvers.SingleOrDefault(a =>
                string.Equals(a.AadId, actor, StringComparison.OrdinalIgnoreCase));
            if (direct is not null) return (stage, direct);
            var delegated = approvers.SingleOrDefault(a =>
                a.Delegates.Any(d => string.Equals(d, actor, StringComparison.OrdinalIgnoreCase)));
            if (delegated is not null) return (stage, delegated);
        }
        throw new InvalidOperationException(
            $"Actor {actor} is not an assigned approver or authorised delegate on approval {request.Reference}");
    }

    private void ActivateStages(TeamsM365ApprovalRequestEntity request,
        List<TeamsM365ApprovalStageEntity> stages, Guid correlationId, CancellationToken cancellationToken)
    {
        var spec = JsonSerializer.Deserialize<M365ApprovalRequestSpec>(request.SpecJson)!;
        var parallel = string.Equals(request.ApprovalType, M365ApprovalTypes.Parallel, StringComparison.Ordinal);
        var activatedOne = false;
        foreach (var stage in stages.Where(s => s.Status == M365ApprovalStageStatusCodes.Waiting)
            .OrderBy(s => s.StageIndex))
        {
            var condition = string.IsNullOrWhiteSpace(stage.ConditionJson) ? null
                : JsonSerializer.Deserialize<M365StageCondition>(stage.ConditionJson);
            if (condition is not null && !ConditionMet(condition, spec))
            {
                stage.Status = M365ApprovalStageStatusCodes.Skipped;
                stage.CompletedAt = DateTime.UtcNow;
                request.AuditHeadHash = AppendAudit(request, "stage.skipped",
                    null, new { stageId = stage.Id, stageIndex = stage.StageIndex, condition }, correlationId);
                continue;
            }
            stage.Status = M365ApprovalStageStatusCodes.Active;
            stage.ActivatedAt = DateTime.UtcNow;
            request.CurrentStageIndex = stage.StageIndex;
            request.AuditHeadHash = AppendAudit(request, "stage.activated",
                null, new { stageId = stage.Id, stageIndex = stage.StageIndex, name = stage.Name }, correlationId);
            activatedOne = true;
            if (!parallel) break;
        }
        // If every stage ended skipped, the workflow cannot proceed — expire it.
        if (!activatedOne && stages.All(s => s.Status != M365ApprovalStageStatusCodes.Waiting)
            && stages.All(s => s.Status is M365ApprovalStageStatusCodes.Approved or M365ApprovalStageStatusCodes.Skipped))
            CompleteRequest(request, M365ApprovalStatusCodes.Approved,
                "All stages approved or conditionally skipped", DateTime.UtcNow, correlationId);
    }

    private static bool ConditionMet(M365StageCondition condition, M365ApprovalRequestSpec spec)
    {
        var actual = condition.Field.Trim().ToLowerInvariant() switch
        {
            "environment" => spec.Environment,
            "approvaltype" or "approval_type" => spec.ApprovalType,
            "configurationid" or "configuration_id" => spec.ConfigurationId,
            "requestingagentid" or "requesting_agent_id" => spec.RequestingAgentId,
            "foureyesrequired" or "four_eyes_required" => spec.FourEyesRequired ? "true" : "false",
            _ => null,
        };
        return actual is not null
            && string.Equals(actual, condition.Equals.Trim(), StringComparison.OrdinalIgnoreCase);
    }

    private async Task AdvanceWorkflowAsync(TeamsM365ApprovalRequestEntity request,
        List<TeamsM365ApprovalStageEntity> stages,
        List<TeamsM365ApprovalDecisionEntity> decisions, Guid correlationId,
        CancellationToken cancellationToken)
    {
        var resolved = stages.Count(s => s.Status
            is M365ApprovalStageStatusCodes.Approved or M365ApprovalStageStatusCodes.Skipped);
        if (resolved == stages.Count)
        {
            // All stages resolved — enforce four-eyes on the final decision set.
            if (request.FourEyesRequired)
            {
                var distinctApprovers = decisions
                    .Where(d => d.Decision == DecisionApprove)
                    .Select(d => d.ActorAadId).Distinct(StringComparer.OrdinalIgnoreCase).Count();
                if (distinctApprovers < 2)
                {
                    request.AuditHeadHash = await AppendAuditAsync(request, "request.four_eyes_unmet",
                        null, new { reference = request.Reference, distinctApprovers },
                        correlationId, cancellationToken);
                    return;
                }
            }
            CompleteRequest(request, M365ApprovalStatusCodes.Approved,
                "All required approvals obtained", DateTime.UtcNow, correlationId);
            return;
        }
        ActivateStages(request, stages, correlationId, cancellationToken);
        // A conditional skip chain may have resolved the workflow.
        if (request.Status == M365ApprovalStatusCodes.Pending
            && stages.All(s => s.Status
                is M365ApprovalStageStatusCodes.Approved or M365ApprovalStageStatusCodes.Skipped))
            await AdvanceWorkflowAsync(request, stages, decisions, correlationId, cancellationToken);
    }

    private void CompleteRequest(TeamsM365ApprovalRequestEntity request, int status,
        string reason, DateTime completedAt, Guid correlationId)
    {
        request.Status = status;
        request.CompletedAt = completedAt;
        request.FinalStatusReason = reason;
        var terminalEvent = status switch
        {
            M365ApprovalStatusCodes.Approved => "request.approved",
            M365ApprovalStatusCodes.Rejected => "request.rejected",
            M365ApprovalStatusCodes.ChangesRequested => "request.changes_requested",
            M365ApprovalStatusCodes.Revoked => "request.revoked",
            M365ApprovalStatusCodes.Cancelled => "request.cancelled",
            _ => "request.completed",
        };
        request.AuditHeadHash = AppendAudit(request, terminalEvent,
            null, new { reference = request.Reference, reason }, correlationId);
        if (status == M365ApprovalStatusCodes.Approved && _resumeSecret.Length > 0)
            request.ResumeToken = ComputeResumeToken(request);
    }

    private string ComputeResumeToken(TeamsM365ApprovalRequestEntity request)
    {
        using var hmac = new HMACSHA256(_resumeSecret);
        var payload = $"{request.Id:N}|{request.Reference}|APPROVED|{request.AuditHeadHash}";
        return Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();
    }

    private async Task<M365ApprovalRequestDto> TransitionTerminalAsync(
        string idOrReference, string actorAadId, string reason,
        int status, string eventType, string mirrorAction, CancellationToken cancellationToken)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(reason);
        var actor = actorAadId.Trim();
        await using var transaction = await _database.Database.BeginTransactionAsync(cancellationToken);
        var request = await LockRequestAsync(idOrReference, cancellationToken);
        var authorized = string.Equals(actor, request.RequestedByAadId, StringComparison.OrdinalIgnoreCase)
            || string.Equals(actor, request.RequestingAgentId, StringComparison.OrdinalIgnoreCase);
        if (!authorized)
            throw new InvalidOperationException("Only the requester or the requesting agent may end this approval");
        if (request.Status == status)
        {
            await transaction.CommitAsync(cancellationToken);
            return await ToDtoAsync(request.Id, cancellationToken)
                ?? throw new InvalidOperationException("Approval request vanished");
        }
        if (request.Status != M365ApprovalStatusCodes.Pending)
            throw new InvalidOperationException("A completed approval cannot be changed");
        var correlationId = request.CorrelationId ?? Guid.NewGuid();
        CompleteRequest(request, status, reason, DateTime.UtcNow, correlationId);
        request.AuditHeadHash = await AppendAuditAsync(request, eventType, actor,
            new { reference = request.Reference, reason }, correlationId, cancellationToken);
        MirrorAudit(request, mirrorAction, actor, new { reference = request.Reference, reason });
        await _database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return await ToDtoAsync(request.Id, cancellationToken)
            ?? throw new InvalidOperationException("Approval request vanished");
    }

    private async Task<M365ApprovalDeliveryDto> DeliverStageCardAsync(
        TeamsM365ApprovalRequestEntity request, TeamsM365ApprovalStageEntity stage,
        Guid correlationId, CancellationToken cancellationToken, string? replyToMessageId = null)
    {
        var delivery = new M365ApprovalDeliveryDto { StageIndex = stage.StageIndex };
        if (string.IsNullOrWhiteSpace(_teamId) || string.IsNullOrWhiteSpace(_channelId))
        {
            delivery.Error = "Teams approvals channel is not configured";
        }
        else
        {
            try
            {
                var dto = await ToDtoAsync(request.Id, cancellationToken)
                    ?? throw new InvalidOperationException("Approval request vanished before delivery");
                var stageDto = dto.Stages.Single(s => s.Index == stage.StageIndex);
                var cardToken = await _cardTokenSigner.GenerateTokenAsync(request.Id, CardActionName, correlationId);
                var card = _cardFactory.CreateM365ApprovalCard(dto, stageDto, cardToken);
                var fallback = $"Approval required: {request.Title} ({request.Reference})";
                var post = replyToMessageId is null
                    ? await _teamsClient.PostAdaptiveCardAsync(_teamId, _channelId, card, fallback, cancellationToken)
                    : await _teamsClient.ReplyWithAdaptiveCardAsync(_teamId, _channelId, replyToMessageId, card, fallback, cancellationToken);
                if (!post.Success)
                {
                    delivery.Error = post.Error ?? "Teams card post failed";
                }
                else
                {
                    delivery.Delivered = true;
                    delivery.TeamId = _teamId;
                    delivery.ChannelId = _channelId;
                    delivery.MessageId = post.MessageId;
                    delivery.WebUrl = post.WebUrl;
                    stage.TeamsTeamId = _teamId;
                    stage.TeamsChannelId = _channelId;
                    stage.TeamsMessageId = post.MessageId;
                    stage.TeamsWebUrl = post.WebUrl;
                }
            }
            catch (Exception error) when (error is not OperationCanceledException)
            {
                _logger.LogError(error, "M365 approval card delivery failed; reference={Reference} stage={StageIndex}",
                    request.Reference, stage.StageIndex);
                delivery.Error = $"Card delivery failed ({error.GetType().Name})";
            }
        }
        if (!delivery.Delivered)
        {
            request.AuditHeadHash = AppendAudit(request, "delivery.failed",
                null, new { stageId = stage.Id, error = delivery.Error }, correlationId);
            MirrorAudit(request, "M365_APPROVAL_DELIVERY_FAILED", null,
                new { reference = request.Reference, stage = stage.StageIndex, error = delivery.Error });
        }
        return delivery;
    }

    private async Task PostStatusUpdateAsync(TeamsM365ApprovalRequestEntity request,
        TeamsM365ApprovalStageEntity stage, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(stage.TeamsTeamId) || string.IsNullOrWhiteSpace(stage.TeamsChannelId)
            || string.IsNullOrWhiteSpace(stage.TeamsMessageId)) return;
        try
        {
            await _teamsClient.ReplyToThreadAsync(stage.TeamsTeamId, stage.TeamsChannelId, stage.TeamsMessageId,
                $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC] {request.Reference} — status: {StatusName(request.Status)}. {request.FinalStatusReason}",
                cancellationToken);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            _logger.LogWarning("Approval status reply failed; reference={Reference} errorType={ErrorType}",
                request.Reference, error.GetType().Name);
        }
    }

    // ── Persistence helpers ───────────────────────────────────────────────────

    private async Task<TeamsM365ApprovalRequestEntity?> FindRequestAsync(
        string idOrReference, bool tracking, CancellationToken cancellationToken)
    {
        var query = tracking ? _database.TeamsM365Requests : _database.TeamsM365Requests.AsNoTracking();
        if (Guid.TryParse(idOrReference, out var id))
            return await query.SingleOrDefaultAsync(r => r.Id == id, cancellationToken);
        return await query.SingleOrDefaultAsync(r => r.Reference == idOrReference.Trim(), cancellationToken);
    }

    private Task<TeamsM365ApprovalRequestEntity> LockRequestAsync(
        string idOrReference, CancellationToken cancellationToken)
    {
        _database.ChangeTracker.Clear();
        if (_database.Database.IsSqlServer())
        {
            return LockRequestSqlServerAsync(idOrReference, cancellationToken);
        }
        return FindUnlockedAsync(idOrReference, cancellationToken);
    }

    private async Task<TeamsM365ApprovalRequestEntity> LockRequestSqlServerAsync(
        string idOrReference, CancellationToken cancellationToken)
    {
        TeamsM365ApprovalRequestEntity? locked;
        if (Guid.TryParse(idOrReference, out var id))
            locked = await _database.TeamsM365Requests.FromSqlInterpolated(
                $"SELECT * FROM teams.m365_approval_request WITH (UPDLOCK, ROWLOCK) WHERE id = {id}")
                .SingleOrDefaultAsync(cancellationToken);
        else
            locked = await _database.TeamsM365Requests.FromSqlInterpolated(
                $"SELECT * FROM teams.m365_approval_request WITH (UPDLOCK, ROWLOCK) WHERE reference = {idOrReference.Trim()}")
                .SingleOrDefaultAsync(cancellationToken);
        return locked ?? throw new InvalidOperationException("Approval request not found");
    }

    private async Task<TeamsM365ApprovalRequestEntity> FindUnlockedAsync(
        string idOrReference, CancellationToken cancellationToken)
        => await FindRequestAsync(idOrReference, tracking: true, cancellationToken)
            ?? throw new InvalidOperationException("Approval request not found");

    private Task<TeamsM365ApprovalRequestEntity> LockRequestAsync(
        Guid requestId, CancellationToken cancellationToken)
        => LockRequestAsync(requestId.ToString("D"), cancellationToken);

    private async Task AcquireAdvisoryLockAsync(string dedupKey, CancellationToken cancellationToken)
    {
        if (!_database.Database.IsSqlServer()) return;
        // SQL Server application lock -- held for the ambient transaction,
        // the same mutual-exclusion semantics pg_advisory_xact_lock provided.
        var lockResource = $"teams-m365-approval:{dedupKey}";
        await _database.Database.ExecuteSqlInterpolatedAsync(
            $"EXEC sp_getapplock @Resource = {lockResource}, @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 10000", cancellationToken);
    }

    private async Task<string> NextReferenceAsync(DateTime now, CancellationToken cancellationToken)
    {
        var prefix = $"KAPR-{now:yyyy}-";
        var last = await _database.TeamsM365Requests.AsNoTracking()
            .Where(r => r.Reference.StartsWith(prefix))
            .OrderByDescending(r => r.Reference).Select(r => r.Reference)
            .FirstOrDefaultAsync(cancellationToken);
        var next = 1;
        if (last is not null && int.TryParse(last[prefix.Length..], out var parsed)) next = parsed + 1;
        for (var attempt = 0; attempt < 100; attempt++, next++)
        {
            var candidate = $"{prefix}{next:D6}";
            if (!await _database.TeamsM365Requests.AnyAsync(r => r.Reference == candidate, cancellationToken))
                return candidate;
        }
        return $"{prefix}{Guid.NewGuid().ToString("N")[..8]}";
    }

    private Task<string> AppendAuditAsync(TeamsM365ApprovalRequestEntity request,
        string eventType, string? actorAadId, object payload, Guid correlationId,
        CancellationToken cancellationToken)
        => Task.FromResult(AppendAudit(request, eventType, actorAadId, payload, correlationId));

    private string AppendAudit(TeamsM365ApprovalRequestEntity request,
        string eventType, string? actorAadId, object payload, Guid correlationId)
    {
        var pendingLocal = _database.TeamsM365Audit.Local.Count(e => e.RequestId == request.Id
            && _database.Entry(e).State == EntityState.Added);
        var maxPersisted = _database.TeamsM365Audit
            .Where(e => e.RequestId == request.Id)
            .Select(e => (long?)e.Sequence).Max() ?? 0;
        var sequence = maxPersisted + pendingLocal + 1;
        var timestamp = DateTime.UtcNow;
        var payloadJson = JsonSerializer.Serialize(payload);
        var previous = request.AuditHeadHash ?? GenesisPrevHash(request.Id);
        var eventHash = ComputeEventHash(request.Id, sequence, eventType, actorAadId,
            payloadJson, timestamp, previous);
        _database.TeamsM365Audit.Add(new TeamsM365ApprovalAuditEntity
        {
            Id = Guid.NewGuid(), RequestId = request.Id, Sequence = sequence, EventType = eventType,
            ActorAadId = actorAadId, PayloadJson = payloadJson, PrevHash = previous,
            EventHash = eventHash, TimestampUtc = timestamp, CorrelationId = correlationId,
        });
        return eventHash;
    }

    /// <summary>
    /// Mirrors the event into the standard teams audit log so the outbox worker
    /// fans it out to Service Bus and the Teams notification webhook.
    /// </summary>
    private void MirrorAudit(TeamsM365ApprovalRequestEntity request, string action,
        string? actorAadId, object payload)
    {
        _database.TeamsAuditLogs.Add(new TeamsAuditLogEntity
        {
            Id = Guid.NewGuid(),
            CaseId = null,
            ActorAadId = actorAadId,
            Action = action,
            ActionCategory = TeamsAuditActionCategories.APPROVAL,
            CorrelationId = request.CorrelationId ?? Guid.NewGuid(),
            Success = true,
            Timestamp = DateTime.UtcNow,
            PayloadJson = JsonSerializer.Serialize(new
            {
                eventType = action,
                causationId = request.CausationId,
                source = "m365-approval-engine",
                requestId = request.Id,
                reference = request.Reference,
                status = request.Status,
                payload,
            }),
        });
    }

    private static string GenesisPrevHash(Guid requestId)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes($"GENESIS:{requestId:N}"))).ToLowerInvariant();

    private static string ComputeEventHash(Guid requestId, long sequence, string eventType,
        string? actorAadId, string? payloadJson, DateTime timestamp, string prevHash)
    {
        // SQL datetime2 round-trips lose DateTime.Kind (read back as Unspecified), which
        // drops the "Z" suffix the write-time Utc value carried in the round-trip format.
        // Normalize to the write-time canonical form so persisted chains verify.
        var canonicalTimestamp = (timestamp.Kind == DateTimeKind.Unspecified
            ? DateTime.SpecifyKind(timestamp, DateTimeKind.Utc)
            : timestamp.ToUniversalTime()).ToString("O");
        var canonical = string.Join('|', prevHash, requestId.ToString("N"), sequence,
            eventType, actorAadId ?? "", payloadJson ?? "", canonicalTimestamp);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    private static string ComputeRequestHash(M365ApprovalRequestSpec spec)
    {
        var canonical = JsonSerializer.Serialize(new
        {
            title = spec.Title.Trim(), details = spec.Details?.Trim(),
            configurationId = spec.ConfigurationId.Trim(),
            configurationSha256 = spec.ConfigurationSha256,
            environment = spec.Environment.Trim().ToUpperInvariant(),
            approvalType = spec.ApprovalType.Trim(), fourEyesRequired = spec.FourEyesRequired,
            requestingAgentId = spec.RequestingAgentId.Trim(),
            requestedByAadId = spec.RequestedByAadId,
            stages = spec.Stages.Select(s => new
            {
                name = s.Name.Trim(), mode = NormalizeMode(s.Mode), quorum = s.Quorum,
                approvers = s.Approvers.Select(a => new
                {
                    aadId = a.AadId, displayName = a.DisplayName.Trim(), role = a.Role,
                    delegates = a.Delegates.OrderBy(d => d, StringComparer.Ordinal).ToList(),
                }).OrderBy(a => a.aadId, StringComparer.Ordinal).ToList(),
                condition = s.Condition,
            }),
            expiresInMinutes = spec.ExpiresInMinutes,
        });
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    private static string ComputeDecisionHash(Guid requestId, Guid stageId, string actor,
        int decision, string? comment, DateTime decidedAt)
    {
        var canonical = string.Join('|', requestId.ToString("N"), stageId.ToString("N"),
            actor.ToLowerInvariant(), decision, comment ?? "", decidedAt.ToString("O"));
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    private static List<M365ApproverRef> DeserializeApprovers(string json)
        => JsonSerializer.Deserialize<List<M365ApproverRef>>(json) ?? new List<M365ApproverRef>();

    private static string? NormalizeSha256(string? value)
    {
        var trimmed = value?.Trim().ToLowerInvariant();
        if (trimmed is null) return null;
        return trimmed.Length == 64 && trimmed.All(Uri.IsHexDigit) ? trimmed
            : throw new ArgumentException("configurationSha256 must be 64 hex characters");
    }

    private static string NormalizeActor(string actorId)
        => Guid.TryParse(actorId?.Trim(), out var actor) && actor != Guid.Empty
            ? actor.ToString("D")
            : throw new ArgumentException("An Entra actor UUID is required", nameof(actorId));

    internal static string StatusName(int status) => status switch
    {
        M365ApprovalStatusCodes.Pending => "PENDING",
        M365ApprovalStatusCodes.Approved => "APPROVED",
        M365ApprovalStatusCodes.Rejected => "REJECTED",
        M365ApprovalStatusCodes.Expired => "EXPIRED",
        M365ApprovalStatusCodes.Cancelled => "CANCELLED",
        M365ApprovalStatusCodes.ChangesRequested => "CHANGES_REQUESTED",
        M365ApprovalStatusCodes.Revoked => "REVOKED",
        _ => "UNKNOWN",
    };

    internal static string StageStatusName(int status) => status switch
    {
        M365ApprovalStageStatusCodes.Waiting => "WAITING",
        M365ApprovalStageStatusCodes.Active => "ACTIVE",
        M365ApprovalStageStatusCodes.Approved => "APPROVED",
        M365ApprovalStageStatusCodes.Rejected => "REJECTED",
        M365ApprovalStageStatusCodes.Skipped => "SKIPPED",
        M365ApprovalStageStatusCodes.Expired => "EXPIRED",
        M365ApprovalStageStatusCodes.ChangesRequested => "CHANGES_REQUESTED",
        _ => "UNKNOWN",
    };

    private async Task<M365ApprovalRequestDto?> ToDtoAsync(Guid requestId, CancellationToken cancellationToken)
    {
        var request = await _database.TeamsM365Requests.AsNoTracking()
            .SingleOrDefaultAsync(r => r.Id == requestId, cancellationToken);
        if (request is null) return null;
        var stages = await _database.TeamsM365Stages.AsNoTracking()
            .Where(s => s.RequestId == requestId).OrderBy(s => s.StageIndex).ToListAsync(cancellationToken);
        var decisions = await _database.TeamsM365Decisions.AsNoTracking()
            .Where(d => d.RequestId == requestId).ToListAsync(cancellationToken);

        var dto = new M365ApprovalRequestDto
        {
            Id = request.Id,
            Reference = request.Reference,
            Title = request.Title,
            Details = request.Details,
            ConfigurationId = request.ConfigurationId,
            ConfigurationSha256 = request.ConfigurationSha256,
            Environment = request.Environment,
            ApprovalType = request.ApprovalType,
            FourEyesRequired = request.FourEyesRequired,
            RequestingAgentId = request.RequestingAgentId,
            RequestingAgentName = request.RequestingAgentName,
            RequestedByAadId = request.RequestedByAadId,
            RequestedByDisplayName = request.RequestedByDisplayName,
            CurrentStageIndex = request.CurrentStageIndex,
            Status = request.Status,
            StatusString = StatusName(request.Status),
            RequestHash = request.RequestHash,
            AuditHeadHash = request.AuditHeadHash,
            ResumeToken = request.ResumeToken,
            CorrelationId = request.CorrelationId ?? Guid.Empty,
            CreatedAt = request.CreatedAt,
            ExpiresAt = request.ExpiresAt,
            CompletedAt = request.CompletedAt,
            FinalStatusReason = request.FinalStatusReason,
        };

        foreach (var stage in stages)
        {
            var stageDto = new M365ApprovalStageDto
            {
                Id = stage.Id,
                Index = stage.StageIndex,
                Name = stage.Name,
                Mode = stage.Mode,
                Quorum = stage.Quorum,
                Status = stage.Status,
                StatusString = StageStatusName(stage.Status),
                Approvers = DeserializeApprovers(stage.ApproversJson),
                TeamsMessageId = stage.TeamsMessageId,
                TeamsWebUrl = stage.TeamsWebUrl,
            };
            foreach (var decision in decisions.Where(d => d.StageId == stage.Id)
                .OrderBy(d => d.DecidedAt))
                stageDto.Decisions.Add(ToDto(decision));
            var decidedPrincipals = stageDto.Decisions
                .Where(d => d.Decision == DecisionApprove)
                .Select(d => d.DelegatedForAadId ?? d.ActorAadId)
                .ToHashSet(StringComparer.OrdinalIgnoreCase);
            stageDto.PendingApproverNames = stageDto.Approvers
                .Where(a => !decidedPrincipals.Contains(a.AadId))
                .Select(a => string.IsNullOrWhiteSpace(a.DisplayName) ? a.AadId : a.DisplayName).ToList();
            dto.Stages.Add(stageDto);
        }
        dto.TeamsDeepLink = dto.Stages
            .Where(s => s.Status == M365ApprovalStageStatusCodes.Active && s.TeamsWebUrl is not null)
            .Select(s => s.TeamsWebUrl).FirstOrDefault()
            ?? dto.Stages.Where(s => s.TeamsWebUrl is not null).Select(s => s.TeamsWebUrl).FirstOrDefault();
        return dto;
    }

    private static M365ApprovalDecisionDto ToDto(TeamsM365ApprovalDecisionEntity decision) => new()
    {
        Id = decision.Id,
        ActorAadId = decision.ActorAadId,
        ActorDisplayName = decision.ActorDisplayName ?? decision.ActorAadId,
        Decision = decision.Decision,
        DecisionString = decision.Decision switch
        {
            DecisionApprove => "APPROVE",
            DecisionReject => "REJECT",
            _ => "REQUEST_CHANGES",
        },
        Comment = decision.Comment,
        DelegatedForAadId = decision.DelegatedForAadId,
        DecisionHash = decision.DecisionHash,
        DecidedAt = decision.DecidedAt,
    };
}

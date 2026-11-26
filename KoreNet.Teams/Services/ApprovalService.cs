using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of approval service for Teams integration.
/// Enforces dual-control approval policy (Treasury + Compliance).
/// </summary>
public sealed class ApprovalService : IApprovalService
{
    private readonly TeamsOptions _options;
    private readonly ILogger<ApprovalService> _logger;
    private readonly ITeamsClient _teamsClient;
    private readonly ITeamsMessageComposer _messageComposer;
    private readonly IAdaptiveCardFactory _cardFactory;

    private readonly TeamsApprovalDbContext _database;

    public ApprovalService(
        IOptions<TeamsOptions> options,
        ILogger<ApprovalService> logger,
        ITeamsClient teamsClient,
        ITeamsMessageComposer messageComposer,
        IAdaptiveCardFactory cardFactory,
        TeamsApprovalDbContext database)
    {
        _options = options.Value;
        _logger = logger;
        _teamsClient = teamsClient;
        _messageComposer = messageComposer;
        _cardFactory = cardFactory;
        _database = database;
    }

    /// <inheritdoc />
    public Task<TeamsApprovalDto> CreateApprovalAsync(
        Guid caseId,
        string actionName,
        string requestedByAadId,
        string requestedByDisplayName,
        Guid correlationId,
        CancellationToken cancellationToken = default)
        => CreateCoreAsync(caseId, actionName, requestedByAadId, requestedByDisplayName, correlationId, null, cancellationToken);

    public Task<TeamsApprovalDto> CreateR1ActivationApprovalAsync(Guid caseId, string requestedByAadId,
        string requestedByDisplayName, Guid correlationId, JsonElement parameters, CancellationToken cancellationToken = default)
        => CreateCoreAsync(caseId, R1ActivationBinding.ActionName, requestedByAadId, requestedByDisplayName,
            correlationId, R1ActivationBinding.Validate(parameters), cancellationToken);

    private async Task<TeamsApprovalDto> CreateCoreAsync(Guid caseId, string actionName, string requestedByAadId,
        string requestedByDisplayName, Guid correlationId, R1ActivationReview? review, CancellationToken cancellationToken)
    {
        if (caseId == Guid.Empty || correlationId == Guid.Empty) throw new ArgumentException("Case and correlation IDs are required");
        ArgumentException.ThrowIfNullOrWhiteSpace(actionName);
        if (actionName.Length > 64) throw new ArgumentException("Action name exceeds 64 characters", nameof(actionName));
        requestedByAadId = NormalizeActor(requestedByAadId);
        var groups = new[] { _options.Approval.TreasuryGroupName, _options.Approval.ComplianceGroupName };
        if (groups.Any(group => string.IsNullOrWhiteSpace(group) || group.Contains(',') || group.Length > 128)
            || groups.Distinct(StringComparer.OrdinalIgnoreCase).Count() != groups.Length
            || _options.Approval.ExpirationHours <= 0)
            throw new InvalidOperationException("Approval policy requires distinct nonempty groups and positive expiry");

        var approvalId = Guid.NewGuid();
        if (actionName == R1ActivationBinding.ActionName && review is null)
            throw new ArgumentException("R1 activation requires an exact parameter review");
        var identityHash = ComputeActionHash(caseId, actionName, correlationId);
        var actionHash = review is null ? identityHash : R1ActivationBinding.ComputeActionHash(caseId, correlationId, review);
        await using var transaction = await _database.Database.BeginTransactionAsync(cancellationToken);
        await _database.Database.ExecuteSqlInterpolatedAsync(
            $"EXEC sp_getapplock @Resource = {identityHash}, @LockMode = 'Exclusive', @LockOwner = 'Transaction'",
            cancellationToken);
        var query = _database.Approvals.AsNoTracking();
        var existing = review is null
            ? await query.SingleOrDefaultAsync(approval => approval.ActionHash == actionHash, cancellationToken)
            : await query.SingleOrDefaultAsync(approval => approval.CaseId == caseId && approval.ActionName == actionName
                && approval.CorrelationId == correlationId, cancellationToken);
        if (existing is not null)
        {
            if (!string.Equals(existing.RequestedByAadId, requestedByAadId, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Approval retry requester mismatch");
            if (existing.ActionHash != actionHash)
                throw new InvalidOperationException("Approval retry parameters changed; a new correlation and review are required");
            await transaction.CommitAsync(cancellationToken);
            return ToDto(existing);
        }

        var approval = new TeamsApprovalDto
        {
            Id = approvalId,
            CaseId = caseId,
            ActionName = actionName,
            ActionHash = actionHash,
            ActionHashShort = actionHash.Substring(0, 8),
            ReviewContextJson = review is null ? null : JsonSerializer.Serialize(review),
            RequiredGroups = new List<string>
            {
                _options.Approval.TreasuryGroupName,
                _options.Approval.ComplianceGroupName
            },
            Status = 0, // PENDING
            StatusString = "PENDING",
            RequestedByAadId = requestedByAadId,
            RequestedByDisplayName = requestedByDisplayName,
            CorrelationId = correlationId,
            CreatedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow.AddHours(_options.Approval.ExpirationHours)
        };

        var entity = new TeamsApprovalEntity
        {
            Id = approval.Id, CaseId = approval.CaseId, ActionName = approval.ActionName,
            ActionHash = actionHash, RequiredGroups = string.Join(',', groups), Status = 0,
            ContextJson = approval.ReviewContextJson,
            RequestedByAadId = requestedByAadId, RequestedByDisplayName = requestedByDisplayName,
            CorrelationId = correlationId, CreatedAt = approval.CreatedAt, ExpiresAt = approval.ExpiresAt
        };
        _database.Approvals.Add(entity);
        AddAudit(entity, "APPROVAL_CREATED", requestedByAadId, null);
        await _database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        _logger.LogInformation("Approval {ApprovalId} persisted; correlationId={CorrelationId}", approvalId, correlationId);

        return approval;
    }

    /// <inheritdoc />
    public async Task<TeamsApprovalDto?> GetApprovalAsync(Guid approvalId, CancellationToken cancellationToken = default)
    {
        var approval = await _database.Approvals.AsNoTracking().SingleOrDefaultAsync(entry => entry.Id == approvalId, cancellationToken);
        return approval is null ? null : ToDto(approval);
    }

    /// <inheritdoc />
    public async Task<TeamsApprovalDto?> GetApprovalByCaseAsync(Guid caseId, CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var approval = await _database.Approvals.AsNoTracking()
            .Where(entry => entry.CaseId == caseId && entry.Status == 0 && entry.ExpiresAt > now)
            .OrderByDescending(entry => entry.CreatedAt).ThenBy(entry => entry.Id).FirstOrDefaultAsync(cancellationToken);
        return approval is null ? null : ToDto(approval);
    }

    /// <inheritdoc />
    public async Task<TeamsApprovalDecisionDto> RecordDecisionAsync(
        Guid approvalId,
        string actorAadId,
        string actorDisplayName,
        string actorGroup,
        int decision,
        string? reason = null,
        CancellationToken cancellationToken = default)
    {
        if (decision is not (1 or 2)) throw new ArgumentOutOfRangeException(nameof(decision));
        actorAadId = NormalizeActor(actorAadId);
        await using var transaction = await _database.Database.BeginTransactionAsync(cancellationToken);
        var entity = await LockApprovalAsync(approvalId, cancellationToken);
        var approval = ToDto(entity);
        var storedDecisions = await _database.Decisions.AsNoTracking()
            .Where(entry => entry.ApprovalId == approvalId).ToListAsync(cancellationToken);
        var replay = storedDecisions.SingleOrDefault(entry => string.Equals(entry.ActorAadId, actorAadId, StringComparison.OrdinalIgnoreCase));
        if (replay is not null)
        {
            if (replay.Decision != decision || replay.ActorGroup != actorGroup || replay.Reason != reason)
                throw new InvalidOperationException("Conflicting approval decision replay");
            await transaction.CommitAsync(cancellationToken);
            return ToDto(replay);
        }

        if (entity.Status != 0) // Not PENDING
        {
            throw new InvalidOperationException($"Approval {approvalId} is not pending (status: {approval.StatusString})");
        }

        if (entity.ExpiresAt is null || entity.ExpiresAt <= DateTime.UtcNow)
        {
            entity.Status = 3;
            entity.CompletedAt = DateTime.UtcNow;
            AddAudit(entity, "APPROVAL_EXPIRED", actorAadId, null);
            await _database.SaveChangesAsync(cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            throw new InvalidOperationException($"Approval {approvalId} has expired");
        }

        if (string.Equals(entity.RequestedByAadId, actorAadId, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Requester cannot approve or reject their own request");
        var existingDecisions = storedDecisions.Select(ToDto).ToList();
        if (existingDecisions.Any(d => d.ActorAadId == actorAadId))
        {
            throw new InvalidOperationException($"Actor {actorAadId} has already voted on approval {approvalId}");
        }

        // Validate actor group
        if (!approval.RequiredGroups.Contains(actorGroup))
        {
            throw new InvalidOperationException($"Actor group {actorGroup} is not authorized for this approval");
        }

        // Check if group already has a decision
        if (existingDecisions.Any(d => d.ActorGroup == actorGroup))
        {
            throw new InvalidOperationException($"Group {actorGroup} has already voted on approval {approvalId}");
        }

        var decisionDto = new TeamsApprovalDecisionDto
        {
            Id = Guid.NewGuid(),
            ApprovalId = approvalId,
            ActorAadId = actorAadId,
            ActorDisplayName = actorDisplayName,
            ActorGroup = actorGroup,
            Decision = decision,
            DecisionString = decision == 1 ? "APPROVE" : "REJECT",
            Reason = reason,
            Timestamp = DateTime.UtcNow
        };

        existingDecisions.Add(decisionDto);

        // Update approval status based on decisions
        await UpdateApprovalStatusAsync(approval, existingDecisions, cancellationToken);
        _database.Decisions.Add(new TeamsApprovalDecisionEntity
        {
            Id = decisionDto.Id, ApprovalId = approvalId, ActorAadId = actorAadId,
            ActorDisplayName = actorDisplayName, ActorGroup = actorGroup, Decision = decision,
            Reason = reason, CorrelationId = entity.CorrelationId, Timestamp = decisionDto.Timestamp.UtcDateTime
        });
        entity.Status = approval.Status;
        entity.CompletedAt = approval.CompletedAt;
        AddAudit(entity, decision == 1 ? "APPROVAL_VOTE_APPROVE" : "APPROVAL_VOTE_REJECT", actorAadId, decisionDto.Id);
        await _database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        _logger.LogInformation("Approval decision persisted; approvalId={ApprovalId}; correlationId={CorrelationId}", approvalId, entity.CorrelationId);

        return decisionDto;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<TeamsApprovalDecisionDto>> GetDecisionsAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default)
    {
        var decisions = await _database.Decisions.AsNoTracking().Where(entry => entry.ApprovalId == approvalId)
            .OrderBy(entry => entry.Timestamp).ThenBy(entry => entry.Id).ToListAsync(cancellationToken);
        return decisions.Select(ToDto).ToArray();
    }

    /// <inheritdoc />
    public async Task<bool> IsApprovedAsync(Guid approvalId, CancellationToken cancellationToken = default)
    {
        var approval = await GetApprovalAsync(approvalId, cancellationToken);
        return approval?.Status == 1; // APPROVED
    }

    /// <inheritdoc />
    public async Task<bool> IsRejectedAsync(Guid approvalId, CancellationToken cancellationToken = default)
    {
        var approval = await GetApprovalAsync(approvalId, cancellationToken);
        return approval?.Status == 2; // REJECTED
    }

    /// <inheritdoc />
    public async Task<bool> IsPendingAsync(Guid approvalId, CancellationToken cancellationToken = default)
    {
        var approval = await GetApprovalAsync(approvalId, cancellationToken);
        return approval?.Status == 0; // PENDING
    }

    /// <inheritdoc />
    public async Task<bool> HasActorVotedAsync(
        Guid approvalId,
        string actorAadId,
        CancellationToken cancellationToken = default)
    {
        var decisions = await GetDecisionsAsync(approvalId, cancellationToken);
        return decisions.Any(d => string.Equals(d.ActorAadId, NormalizeActor(actorAadId), StringComparison.OrdinalIgnoreCase));
    }

    /// <inheritdoc />
    public async Task<bool> HasGroupVotedAsync(
        Guid approvalId,
        string groupName,
        CancellationToken cancellationToken = default)
    {
        var decisions = await GetDecisionsAsync(approvalId, cancellationToken);
        return decisions.Any(d => d.ActorGroup == groupName);
    }

    /// <inheritdoc />
    public async Task<TeamsApprovalDto> CancelApprovalAsync(
        Guid approvalId,
        string cancelledByAadId,
        string reason,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Cancelling approval {ApprovalId} by {Actor}", approvalId, cancelledByAadId);

        ArgumentException.ThrowIfNullOrWhiteSpace(reason);
        return await TransitionAsync(approvalId, 4, NormalizeActor(cancelledByAadId), reason, cancellationToken);
    }

    /// <inheritdoc />
    public async Task<TeamsApprovalDto> ExpireApprovalAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Expiring approval {ApprovalId}", approvalId);

        return await TransitionAsync(approvalId, 3, null, "Approval deadline reached", cancellationToken);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<TeamsApprovalDto>> GetPendingApprovalsAsync(CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var pending = await _database.Approvals.AsNoTracking().Where(entry => entry.Status == 0 && entry.ExpiresAt > now)
            .OrderBy(entry => entry.CreatedAt).ThenBy(entry => entry.Id).ToListAsync(cancellationToken);
        return pending.Select(ToDto).ToArray();
    }

    /// <inheritdoc />
    public string ComputeActionHash(Guid caseId, string actionName, Guid correlationId)
    {
        var payload = $"{caseId:N}|{actionName.ToUpperInvariant()}|{correlationId:N}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(payload));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    /// <inheritdoc />
    public bool ValidateActionHash(Guid caseId, string actionName, Guid correlationId, string providedHash)
    {
        var expectedHash = ComputeActionHash(caseId, actionName, correlationId);
        return string.Equals(expectedHash, providedHash, StringComparison.OrdinalIgnoreCase);
    }

    private async Task<TeamsApprovalEntity> LockApprovalAsync(Guid approvalId, CancellationToken cancellationToken)
    {
        _database.ChangeTracker.Clear();
        var approvals = _database.Database.IsSqlServer()
            ? _database.Approvals.FromSqlInterpolated($"SELECT * FROM teams.teams_approval WITH (UPDLOCK) WHERE id = {approvalId}")
            : _database.Approvals.FromSqlInterpolated($"SELECT * FROM teams.teams_approval WHERE id = {approvalId} FOR UPDATE");
        return await approvals.SingleOrDefaultAsync(cancellationToken) ?? throw new InvalidOperationException("Approval not found");
    }

    private async Task<TeamsApprovalDto> TransitionAsync(Guid approvalId, int status, string? actorId,
        string reason, CancellationToken cancellationToken)
    {
        await using var transaction = await _database.Database.BeginTransactionAsync(cancellationToken);
        var approval = await LockApprovalAsync(approvalId, cancellationToken);
        if (approval.Status == status) return ToDto(approval);
        if (approval.Status != 0) throw new InvalidOperationException("Terminal approval cannot be changed");
        if (status == 3 && approval.ExpiresAt > DateTime.UtcNow)
            throw new InvalidOperationException("Approval has not expired");
        approval.Status = status;
        approval.CompletedAt = DateTime.UtcNow;
        approval.FinalStatusReason = reason;
        AddAudit(approval, status == 3 ? "APPROVAL_EXPIRED" : "APPROVAL_CANCELLED", actorId, null);
        await _database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return ToDto(approval);
    }

    private void AddAudit(TeamsApprovalEntity approval, string action, string? actorId, Guid? decisionId)
    {
        _database.Audit.Add(new TeamsAuditLogEntity
        {
            Id = Guid.NewGuid(), CaseId = approval.CaseId, ActorAadId = actorId,
            Action = action, ActionCategory = "APPROVAL", CorrelationId = approval.CorrelationId
                ?? throw new InvalidOperationException("Approval has no correlation ID"),
            Success = true, Timestamp = DateTime.UtcNow,
            PayloadJson = JsonSerializer.Serialize(new { approvalId = approval.Id, decisionId, status = approval.Status,
                eventType = action, causationId = approval.CorrelationId, source = "teams-approval-service" })
        });
    }

    private static string NormalizeActor(string actorId) => Guid.TryParse(actorId, out var actor) && actor != Guid.Empty
        ? actor.ToString("D") : throw new ArgumentException("Entra actor UUID is required", nameof(actorId));

    private static TeamsApprovalDto ToDto(TeamsApprovalEntity approval)
    {
        var status = approval.Status == 0 && (approval.ExpiresAt is null || approval.ExpiresAt <= DateTime.UtcNow) ? 3 : approval.Status;
        return new TeamsApprovalDto
        {
            Id = approval.Id, CaseId = approval.CaseId, ActionName = approval.ActionName, ActionHash = approval.ActionHash,
            ReviewContextJson = approval.ContextJson,
            ActionHashShort = approval.ActionHash[..Math.Min(8, approval.ActionHash.Length)],
            RequiredGroups = approval.RequiredGroups.Split(',', StringSplitOptions.RemoveEmptyEntries).ToList(),
            Status = status, StatusString = StatusName(status), RequestedByAadId = approval.RequestedByAadId ?? "",
            RequestedByDisplayName = approval.RequestedByDisplayName ?? "", CorrelationId = approval.CorrelationId ?? Guid.Empty,
            CreatedAt = approval.CreatedAt, ExpiresAt = approval.ExpiresAt ?? approval.CreatedAt, CompletedAt = approval.CompletedAt
        };
    }

    private static TeamsApprovalDecisionDto ToDto(TeamsApprovalDecisionEntity decision) => new()
    {
        Id = decision.Id, ApprovalId = decision.ApprovalId, ActorAadId = decision.ActorAadId,
        ActorDisplayName = decision.ActorDisplayName, ActorGroup = decision.ActorGroup, Decision = decision.Decision,
        DecisionString = decision.Decision == 1 ? "APPROVE" : "REJECT", Reason = decision.Reason, Timestamp = decision.Timestamp
    };

    private static string StatusName(int status) => status switch
    {
        0 => "PENDING", 1 => "APPROVED", 2 => "REJECTED", 3 => "EXPIRED", 4 => "CANCELLED",
        _ => throw new InvalidOperationException("Unknown approval status")
    };

    private Task UpdateApprovalStatusAsync(
        TeamsApprovalDto approval,
        List<TeamsApprovalDecisionDto> decisions,
        CancellationToken cancellationToken)
    {
        // Check for any rejection - immediate rejection
        if (decisions.Any(d => d.Decision == 2)) // REJECT
        {
            approval.Status = 2; // REJECTED
            approval.StatusString = "REJECTED";
            approval.CompletedAt = DateTime.UtcNow;
            _logger.LogInformation("Approval {ApprovalId} rejected", approval.Id);
            return Task.CompletedTask;
        }

        // Check if all required groups have approved
        var approvedGroups = decisions
            .Where(d => d.Decision == 1) // APPROVE
            .Select(d => d.ActorGroup)
            .ToHashSet();

        var allGroupsApproved = approval.RequiredGroups.All(g => approvedGroups.Contains(g));

        if (allGroupsApproved)
        {
            approval.Status = 1; // APPROVED
            approval.StatusString = "APPROVED";
            approval.CompletedAt = DateTime.UtcNow;
            _logger.LogInformation("Approval {ApprovalId} approved (all groups)", approval.Id);
        }

        return Task.CompletedTask;
    }
}

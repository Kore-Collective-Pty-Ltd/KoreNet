using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Security.Cryptography;
using System.Text;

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

    // In-memory storage for approvals (in production, use database)
    private readonly Dictionary<Guid, TeamsApprovalDto> _approvals = new();
    private readonly Dictionary<Guid, List<TeamsApprovalDecisionDto>> _decisions = new();

    public ApprovalService(
        IOptions<TeamsOptions> options,
        ILogger<ApprovalService> logger,
        ITeamsClient teamsClient,
        ITeamsMessageComposer messageComposer,
        IAdaptiveCardFactory cardFactory)
    {
        _options = options.Value;
        _logger = logger;
        _teamsClient = teamsClient;
        _messageComposer = messageComposer;
        _cardFactory = cardFactory;
    }

    /// <inheritdoc />
    public async Task<TeamsApprovalDto> CreateApprovalAsync(
        Guid caseId,
        string actionName,
        string requestedByAadId,
        string requestedByDisplayName,
        Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Creating approval for case {CaseId}, action {Action}", caseId, actionName);

        var approvalId = new Guid(RandomNumberGenerator.GetBytes(16));
        var actionHash = ComputeActionHash(caseId, actionName, correlationId);

        var approval = new TeamsApprovalDto
        {
            Id = approvalId,
            CaseId = caseId,
            ActionName = actionName,
            ActionHash = actionHash,
            ActionHashShort = actionHash.Substring(0, 8),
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

        _approvals[approvalId] = approval;
        _decisions[approvalId] = new List<TeamsApprovalDecisionDto>();

        _logger.LogInformation("Approval {ApprovalId} created for case {CaseId}", approvalId, caseId);

        return approval;
    }

    /// <inheritdoc />
    public Task<TeamsApprovalDto?> GetApprovalAsync(Guid approvalId, CancellationToken cancellationToken = default)
    {
        _approvals.TryGetValue(approvalId, out var approval);
        return Task.FromResult(approval); // Production: sync result wrapped
    }

    /// <inheritdoc />
    public Task<TeamsApprovalDto?> GetApprovalByCaseAsync(Guid caseId, CancellationToken cancellationToken = default)
    {
        var approval = _approvals.Values.FirstOrDefault(a => a.CaseId == caseId && a.Status == 0);
        return Task.FromResult(approval); // Production: sync result wrapped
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
        _logger.LogInformation("Recording decision for approval {ApprovalId} by {Actor} ({Group}): {Decision}",
            approvalId, actorDisplayName, actorGroup, decision);

        if (!_approvals.TryGetValue(approvalId, out var approval))
        {
            throw new InvalidOperationException($"Approval {approvalId} not found");
        }

        if (approval.Status != 0) // Not PENDING
        {
            throw new InvalidOperationException($"Approval {approvalId} is not pending (status: {approval.StatusString})");
        }

        if (approval.ExpiresAt < DateTime.UtcNow)
        {
            approval.Status = 3; // EXPIRED
            approval.StatusString = "EXPIRED";
            throw new InvalidOperationException($"Approval {approvalId} has expired");
        }

        // Check if actor already voted
        var existingDecisions = _decisions[approvalId];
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
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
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

        _logger.LogInformation("Decision recorded for approval {ApprovalId}: {Decision} by {Actor}",
            approvalId, decisionDto.DecisionString, actorDisplayName);

        return decisionDto;
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsApprovalDecisionDto>> GetDecisionsAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default)
    {
        if (_decisions.TryGetValue(approvalId, out var decisions))
        {
            return Task.FromResult<IReadOnlyList<TeamsApprovalDecisionDto>>(decisions.AsReadOnly());
        }
        return Task.FromResult<IReadOnlyList<TeamsApprovalDecisionDto>>(Array.Empty<TeamsApprovalDecisionDto>());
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
        return decisions.Any(d => d.ActorAadId == actorAadId);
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

        if (!_approvals.TryGetValue(approvalId, out var approval))
        {
            throw new InvalidOperationException($"Approval {approvalId} not found");
        }

        approval.Status = 4; // CANCELLED
        approval.StatusString = "CANCELLED";
        approval.CompletedAt = DateTime.UtcNow;

        return approval;
    }

    /// <inheritdoc />
    public async Task<TeamsApprovalDto> ExpireApprovalAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Expiring approval {ApprovalId}", approvalId);

        if (!_approvals.TryGetValue(approvalId, out var approval))
        {
            throw new InvalidOperationException($"Approval {approvalId} not found");
        }

        approval.Status = 3; // EXPIRED
        approval.StatusString = "EXPIRED";
        approval.CompletedAt = DateTime.UtcNow;

        return approval;
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsApprovalDto>> GetPendingApprovalsAsync(CancellationToken cancellationToken = default)
    {
        var pending = _approvals.Values.Where(a => a.Status == 0).ToList();
        return Task.FromResult<IReadOnlyList<TeamsApprovalDto>>(pending.AsReadOnly());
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

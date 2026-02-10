using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Security.Cryptography;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of case service for Teams integration.
/// Manages case lifecycle, deduplication, and Teams thread mapping.
/// </summary>
public sealed class CaseService : ICaseService
{
    private readonly TeamsOptions _options;
    private readonly ILogger<CaseService> _logger;
    private readonly ITeamsClient _teamsClient;
    private readonly ITeamsRoutingPolicy _routingPolicy;
    private readonly ITeamsMessageComposer _messageComposer;
    private readonly ICaseStateMachine _stateMachine;

    public CaseService(
        IOptions<TeamsOptions> options,
        ILogger<CaseService> logger,
        ITeamsClient teamsClient,
        ITeamsRoutingPolicy routingPolicy,
        ITeamsMessageComposer messageComposer,
        ICaseStateMachine stateMachine)
    {
        _options = options.Value;
        _logger = logger;
        _teamsClient = teamsClient;
        _routingPolicy = routingPolicy;
        _messageComposer = messageComposer;
        _stateMachine = stateMachine;
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto> CreateCaseAsync(
        KoreNetEventDto eventDto,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Creating new case for KoreId {KoreId}, Bank {Bank}", eventDto.KoreId, eventDto.Bank);

        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var routing = _routingPolicy.GetRoutingForEvent(eventDto);

        var caseDto = new TeamsCaseDto
        {
            Id = caseId,
            KoreId = eventDto.KoreId ?? Guid.Empty,
            Uetr = eventDto.Uetr,
            Trn = eventDto.Trn,
            Bank = eventDto.Bank,
            Severity = ParseSeverity(eventDto.Severity),
            State = 0, // OPEN
            StateString = "OPEN",
            CurrentMilestone = eventDto.CurrentMilestone,
            TeamsTeamId = routing.TeamId,
            TeamsChannelId = routing.ChannelId,
            Amount = eventDto.Amount,
            Currency = eventDto.Currency,
            HumanSummary = eventDto.HumanSummary,
            NextAction = eventDto.NextAction,
            CorrelationId = eventDto.CorrelationId,
            EventType = eventDto.EventType,
            CreatedAt = DateTime.UtcNow
        };

        // Post root message to Teams
        var rootMessage = _messageComposer.ComposeRootCaseMessage(caseDto, eventDto);
        var postResult = await _teamsClient.PostMessageAsync(
            routing.TeamId,
            routing.ChannelId,
            rootMessage,
            GetImportanceFromSeverity(eventDto.Severity),
            cancellationToken);

        if (postResult.Success)
        {
            caseDto.TeamsMessageId = postResult.MessageId;
            caseDto.TeamsWebUrl = postResult.WebUrl;
            _logger.LogInformation("Case {CaseId} created with Teams message {MessageId}", caseId, postResult.MessageId);
        }
        else
        {
            _logger.LogWarning("Failed to post Teams message for case {CaseId}: {Error}", caseId, postResult.Error);
        }

        caseDto.CaseUrl = GetCaseUrl(caseId);

        return caseDto;
    }

    /// <inheritdoc />
    public Task<TeamsCaseDto?> GetCaseAsync(Guid caseId, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Getting case {CaseId}", caseId);
        // In production, this would query the database
        // For now, return null to indicate case not found in memory
        return Task.FromResult<TeamsCaseDto?>(null);
    }

    /// <inheritdoc />
    public Task<TeamsCaseDto?> FindCaseByKoreIdAsync(Guid koreId, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Finding case by KoreId {KoreId}", koreId);
        // In production, this would query the database
        return Task.FromResult<TeamsCaseDto?>(null);
    }

    /// <inheritdoc />
    public Task<TeamsCaseDto?> FindCaseByUetrAsync(Guid uetr, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Finding case by UETR {Uetr}", uetr);
        // In production, this would query the database
        return Task.FromResult<TeamsCaseDto?>(null);
    }

    /// <inheritdoc />
    public Task<TeamsCaseDto?> FindCaseByTrnAsync(string trn, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Finding case by TRN {Trn}", trn);
        // In production, this would query the database
        return Task.FromResult<TeamsCaseDto?>(null);
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto> FindOrCreateCaseAsync(
        KoreNetEventDto eventDto,
        CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Finding or creating case for KoreId {KoreId}", eventDto.KoreId);

        // Try to find existing case by identifiers
        TeamsCaseDto? existingCase = null;

        if (eventDto.KoreId.HasValue)
        {
            existingCase = await FindCaseByKoreIdAsync(eventDto.KoreId.Value, cancellationToken);
        }

        if (existingCase == null && eventDto.Uetr.HasValue)
        {
            existingCase = await FindCaseByUetrAsync(eventDto.Uetr.Value, cancellationToken);
        }

        if (existingCase == null && !string.IsNullOrEmpty(eventDto.Trn))
        {
            existingCase = await FindCaseByTrnAsync(eventDto.Trn, cancellationToken);
        }

        if (existingCase != null)
        {
            _logger.LogDebug("Found existing case {CaseId} for KoreId {KoreId}", existingCase.Id, eventDto.KoreId);
            return existingCase;
        }

        // Create new case
        return await CreateCaseAsync(eventDto, cancellationToken);
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto> UpdateCaseStateAsync(
        Guid caseId,
        int newState,
        string updateSummary,
        string nextAction,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Updating case {CaseId} state to {NewState}", caseId, newState);

        var caseDto = await GetCaseAsync(caseId, cancellationToken);
        if (caseDto == null)
        {
            throw new InvalidOperationException($"Case {caseId} not found");
        }

        var oldState = caseDto.State;
        caseDto.State = newState;
        caseDto.StateString = _stateMachine.GetStateName(newState);
        caseDto.NextAction = nextAction;
        caseDto.UpdatedAt = DateTime.UtcNow;

        // Post update to Teams thread
        if (!string.IsNullOrEmpty(caseDto.TeamsMessageId))
        {
            var updateMessage = _messageComposer.ComposeUpdateMessage(
                caseDto,
                updateSummary,
                $"State changed from {_stateMachine.GetStateName(oldState)} to {caseDto.StateString}",
                nextAction);

            await _teamsClient.ReplyToThreadAsync(
                caseDto.TeamsTeamId,
                caseDto.TeamsChannelId,
                caseDto.TeamsMessageId,
                updateMessage,
                cancellationToken);
        }

        return caseDto;
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto> UpdateTeamsThreadAsync(
        Guid caseId,
        string teamId,
        string channelId,
        string messageId,
        string? webUrl = null,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Updating Teams thread for case {CaseId}", caseId);

        var caseDto = await GetCaseAsync(caseId, cancellationToken);
        if (caseDto == null)
        {
            throw new InvalidOperationException($"Case {caseId} not found");
        }

        caseDto.TeamsTeamId = teamId;
        caseDto.TeamsChannelId = channelId;
        caseDto.TeamsMessageId = messageId;
        caseDto.TeamsWebUrl = webUrl;
        caseDto.UpdatedAt = DateTime.UtcNow;

        return caseDto;
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto> UpdateCaseDetailsAsync(
        Guid caseId,
        string? humanSummary = null,
        string? nextAction = null,
        string? currentMilestone = null,
        CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Updating case details for {CaseId}", caseId);

        var caseDto = await GetCaseAsync(caseId, cancellationToken);
        if (caseDto == null)
        {
            throw new InvalidOperationException($"Case {caseId} not found");
        }

        if (humanSummary != null) caseDto.HumanSummary = humanSummary;
        if (nextAction != null) caseDto.NextAction = nextAction;
        if (currentMilestone != null) caseDto.CurrentMilestone = currentMilestone;
        caseDto.UpdatedAt = DateTime.UtcNow;

        return caseDto;
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto> ResolveCaseAsync(
        Guid caseId,
        string finalMilestone,
        string proofRef,
        string resolvedBy,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Resolving case {CaseId} with milestone {Milestone}", caseId, finalMilestone);

        var caseDto = await GetCaseAsync(caseId, cancellationToken);
        if (caseDto == null)
        {
            throw new InvalidOperationException($"Case {caseId} not found");
        }

        caseDto.State = 5; // RESOLVED
        caseDto.StateString = "RESOLVED";
        caseDto.CurrentMilestone = finalMilestone;
        caseDto.ResolvedAt = DateTime.UtcNow;
        caseDto.ResolvedBy = resolvedBy;
        caseDto.ResolutionProof = proofRef;
        caseDto.UpdatedAt = DateTime.UtcNow;

        // Post resolution message to Teams thread
        if (!string.IsNullOrEmpty(caseDto.TeamsMessageId))
        {
            var timeToResolve = caseDto.ResolvedAt.Value - caseDto.CreatedAt;
            var resolutionMessage = _messageComposer.ComposeResolutionMessage(
                caseDto,
                finalMilestone,
                proofRef,
                resolvedBy,
                timeToResolve);

            await _teamsClient.ReplyToThreadAsync(
                caseDto.TeamsTeamId,
                caseDto.TeamsChannelId,
                caseDto.TeamsMessageId,
                resolutionMessage,
                cancellationToken);
        }

        return caseDto;
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsCaseDto>> GetCasesByBankAsync(
        string bank,
        int? state = null,
        CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Getting cases for bank {Bank}, state {State}", bank, state);
        // In production, this would query the database
        return Task.FromResult<IReadOnlyList<TeamsCaseDto>>(Array.Empty<TeamsCaseDto>());
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsCaseDto>> GetOpenCasesAsync(CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Getting open cases");
        // In production, this would query the database
        return Task.FromResult<IReadOnlyList<TeamsCaseDto>>(Array.Empty<TeamsCaseDto>());
    }

    /// <inheritdoc />
    public string GetCaseUrl(Guid caseId)
    {
        return $"{_options.Message.CaseBaseUrl}/{caseId}";
    }

    /// <inheritdoc />
    public async Task SetPackUrlAsync(
        Guid caseId,
        string packUrl,
        CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Setting pack URL for case {CaseId}", caseId);

        var caseDto = await GetCaseAsync(caseId, cancellationToken);
        if (caseDto == null)
        {
            throw new InvalidOperationException($"Case {caseId} not found");
        }

        caseDto.PackUrl = packUrl;
        caseDto.UpdatedAt = DateTime.UtcNow;
    }

    private static int ParseSeverity(string severity)
    {
        return severity.ToUpperInvariant() switch
        {
            "CRITICAL" or "CRIT" => 2,
            "WARNING" or "WARN" => 1,
            _ => 0
        };
    }

    private static string GetImportanceFromSeverity(string severity)
    {
        return severity.ToUpperInvariant() switch
        {
            "CRITICAL" or "CRIT" => "urgent",
            "WARNING" or "WARN" => "high",
            _ => "normal"
        };
    }
}

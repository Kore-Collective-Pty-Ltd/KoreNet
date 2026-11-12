using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Security.Cryptography;
using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;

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
    private readonly FabricDbContext _database;

    public CaseService(
        IOptions<TeamsOptions> options,
        ILogger<CaseService> logger,
        ITeamsClient teamsClient,
        ITeamsRoutingPolicy routingPolicy,
        ITeamsMessageComposer messageComposer,
        ICaseStateMachine stateMachine,
        FabricDbContext database)
    {
        _options = options.Value;
        _logger = logger;
        _teamsClient = teamsClient;
        _routingPolicy = routingPolicy;
        _messageComposer = messageComposer;
        _stateMachine = stateMachine;
        _database = database;
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto> CreateCaseAsync(
        KoreNetEventDto eventDto,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Creating new case for KoreId {KoreId}, Bank {Bank}", eventDto.KoreId, eventDto.Bank);

        var caseId = Guid.NewGuid();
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

        if (eventDto.CorrelationId == Guid.Empty) throw new ArgumentException("Case correlation ID is required");
        caseDto.CaseUrl = GetCaseUrl(caseId);
        await using (var transaction = await _database.Database.BeginTransactionAsync(cancellationToken))
        {
            var lockKey = BitConverter.ToInt64(SHA256.HashData(eventDto.CorrelationId.ToByteArray()));
            await _database.Database.ExecuteSqlInterpolatedAsync($"SELECT pg_advisory_xact_lock({lockKey})", cancellationToken);
            var existing = await _database.TeamsCases.AsNoTracking()
                .SingleOrDefaultAsync(entry => entry.CorrelationId == eventDto.CorrelationId, cancellationToken);
            if (existing is not null)
            {
                if (existing.KoreId != caseDto.KoreId || existing.Uetr != caseDto.Uetr || existing.Trn != caseDto.Trn
                    || existing.Bank != caseDto.Bank || existing.Amount != caseDto.Amount || existing.Currency != caseDto.Currency)
                    throw new InvalidOperationException("Case correlation reused for different input");
                return ToDto(existing);
            }
            _database.TeamsCases.Add(ToEntity(caseDto));
            await _database.SaveChangesAsync(cancellationToken);
            await transaction.CommitAsync(cancellationToken);
        }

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
            await UpdateTeamsThreadAsync(caseId, routing.TeamId, routing.ChannelId,
                postResult.MessageId!, postResult.WebUrl, cancellationToken);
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
    public async Task<TeamsCaseDto?> GetCaseAsync(Guid caseId, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Getting case {CaseId}", caseId);
        var entry = await _database.TeamsCases.AsNoTracking().SingleOrDefaultAsync(item => item.Id == caseId, cancellationToken);
        return entry is null ? null : ToDto(entry);
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto?> FindCaseByKoreIdAsync(Guid koreId, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Finding case by KoreId {KoreId}", koreId);
        if (koreId == Guid.Empty) return null;
        var entry = await _database.TeamsCases.AsNoTracking().Where(item => item.KoreId == koreId)
            .OrderByDescending(item => item.CreatedAt).ThenBy(item => item.Id).FirstOrDefaultAsync(cancellationToken);
        return entry is null ? null : ToDto(entry);
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto?> FindCaseByUetrAsync(Guid uetr, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Finding case by UETR {Uetr}", uetr);
        var entry = await _database.TeamsCases.AsNoTracking().Where(item => item.Uetr == uetr)
            .OrderByDescending(item => item.CreatedAt).ThenBy(item => item.Id).FirstOrDefaultAsync(cancellationToken);
        return entry is null ? null : ToDto(entry);
    }

    /// <inheritdoc />
    public async Task<TeamsCaseDto?> FindCaseByTrnAsync(string trn, CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Finding case by TRN {Trn}", trn);
        ArgumentException.ThrowIfNullOrWhiteSpace(trn);
        var entry = await _database.TeamsCases.AsNoTracking().Where(item => item.Trn == trn)
            .OrderByDescending(item => item.CreatedAt).ThenBy(item => item.Id).FirstOrDefaultAsync(cancellationToken);
        return entry is null ? null : ToDto(entry);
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
        var updated = await _database.TeamsCases.Where(entry => entry.Id == caseId && entry.State == oldState)
            .ExecuteUpdateAsync(update => update.SetProperty(entry => entry.State, newState)
                .SetProperty(entry => entry.NextAction, nextAction).SetProperty(entry => entry.UpdatedAt, DateTime.UtcNow), cancellationToken);
        if (updated != 1) throw new InvalidOperationException("Case state changed concurrently");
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
        await _database.TeamsCases.Where(entry => entry.Id == caseId).ExecuteUpdateAsync(update => update
            .SetProperty(entry => entry.TeamsTeamId, teamId).SetProperty(entry => entry.TeamsChannelId, channelId)
            .SetProperty(entry => entry.TeamsMessageId, messageId).SetProperty(entry => entry.TeamsWebUrl, webUrl)
            .SetProperty(entry => entry.UpdatedAt, DateTime.UtcNow), cancellationToken);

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
        await _database.TeamsCases.Where(entry => entry.Id == caseId).ExecuteUpdateAsync(update => update
            .SetProperty(entry => entry.HumanSummary, entry => humanSummary ?? entry.HumanSummary)
            .SetProperty(entry => entry.NextAction, entry => nextAction ?? entry.NextAction)
            .SetProperty(entry => entry.CurrentMilestone, entry => currentMilestone ?? entry.CurrentMilestone)
            .SetProperty(entry => entry.UpdatedAt, DateTime.UtcNow), cancellationToken);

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
        await _database.TeamsCases.Where(entry => entry.Id == caseId).ExecuteUpdateAsync(update => update
            .SetProperty(entry => entry.State, 5).SetProperty(entry => entry.CurrentMilestone, finalMilestone)
            .SetProperty(entry => entry.ResolvedAt, DateTime.UtcNow).SetProperty(entry => entry.ResolvedBy, resolvedBy)
            .SetProperty(entry => entry.ResolutionProof, proofRef).SetProperty(entry => entry.UpdatedAt, DateTime.UtcNow), cancellationToken);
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
    public async Task<IReadOnlyList<TeamsCaseDto>> GetCasesByBankAsync(
        string bank,
        int? state = null,
        CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Getting cases for bank {Bank}, state {State}", bank, state);
        var cases = await _database.TeamsCases.AsNoTracking().Where(entry => entry.Bank == bank && (state == null || entry.State == state))
            .OrderByDescending(entry => entry.CreatedAt).ThenBy(entry => entry.Id).ToListAsync(cancellationToken);
        return cases.Select(ToDto).ToArray();
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<TeamsCaseDto>> GetOpenCasesAsync(CancellationToken cancellationToken = default)
    {
        _logger.LogDebug("Getting open cases");
        var cases = await _database.TeamsCases.AsNoTracking().Where(entry => entry.State < 5)
            .OrderBy(entry => entry.CreatedAt).ThenBy(entry => entry.Id).ToListAsync(cancellationToken);
        return cases.Select(ToDto).ToArray();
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
        await _database.TeamsCases.Where(entry => entry.Id == caseId).ExecuteUpdateAsync(update => update
            .SetProperty(entry => entry.PackUrl, packUrl).SetProperty(entry => entry.UpdatedAt, DateTime.UtcNow), cancellationToken);
    }

    private static TeamsCaseEntity ToEntity(TeamsCaseDto value) => new()
    {
        Id = value.Id, KoreId = value.KoreId, Uetr = value.Uetr, Trn = value.Trn, Bank = value.Bank,
        Severity = value.Severity, State = value.State, CurrentMilestone = value.CurrentMilestone,
        TeamsTeamId = value.TeamsTeamId, TeamsChannelId = value.TeamsChannelId,
        TeamsMessageId = value.TeamsMessageId, TeamsWebUrl = value.TeamsWebUrl,
        Amount = value.Amount, Currency = value.Currency, HumanSummary = value.HumanSummary,
        NextAction = value.NextAction, PackUrl = value.PackUrl, CaseUrl = value.CaseUrl,
        CorrelationId = value.CorrelationId, EventType = value.EventType, CreatedAt = value.CreatedAt,
        UpdatedAt = value.UpdatedAt, ResolvedAt = value.ResolvedAt, ResolvedBy = value.ResolvedBy,
        ResolutionProof = value.ResolutionProof
    };

    private TeamsCaseDto ToDto(TeamsCaseEntity value)
    {
        return new TeamsCaseDto
        {
            Id = value.Id, KoreId = value.KoreId, Uetr = value.Uetr, Trn = value.Trn, Bank = value.Bank,
            Severity = value.Severity, State = value.State, StateString = _stateMachine.GetStateName(value.State),
            CurrentMilestone = value.CurrentMilestone, TeamsTeamId = value.TeamsTeamId, TeamsChannelId = value.TeamsChannelId,
            TeamsMessageId = value.TeamsMessageId, TeamsWebUrl = value.TeamsWebUrl,
            Amount = value.Amount, Currency = value.Currency, HumanSummary = value.HumanSummary,
            NextAction = value.NextAction, PackUrl = value.PackUrl, CaseUrl = value.CaseUrl,
            CorrelationId = value.CorrelationId ?? Guid.Empty, EventType = value.EventType,
            CreatedAt = value.CreatedAt, UpdatedAt = value.UpdatedAt ?? value.CreatedAt, ResolvedAt = value.ResolvedAt,
            ResolvedBy = value.ResolvedBy, ResolutionProof = value.ResolutionProof
        };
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

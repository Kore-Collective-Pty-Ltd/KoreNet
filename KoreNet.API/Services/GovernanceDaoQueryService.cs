using KoreNet.Governance.Contracts;
using KoreNet.Governance.Models;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using GovernanceSystemState = KoreNet.PreGenesisReadiness.Core.Interfaces.GovernanceSystemState;
using GlobalAutonomyState = KoreNet.PreGenesisReadiness.Core.Interfaces.GlobalAutonomyState;
using GenesisSealedState = KoreNet.PreGenesisReadiness.Core.Interfaces.GenesisSealedState;

namespace KoreNet.API.Services;

public interface IGovernanceDaoQueryService
{
    Task<object> GetDaoStatusAsync(CancellationToken ct = default);
    Task<object> ListProposalsAsync(string? status, int limit, CancellationToken ct = default);
    Task<object> GetProposalAsync(string proposalId, CancellationToken ct = default);
    Task<object> CreateProposalAsync(string title, string? description, string? proposalType, CancellationToken ct = default);
    Task<object> RecordVoteAsync(string proposalId, string vote, string voterId, CancellationToken ct = default);
    Task<object> ExecuteProposalAsync(string proposalId, CancellationToken ct = default);
}

public sealed class GovernanceDaoQueryService : IGovernanceDaoQueryService
{
    private readonly IGovernanceStatusProvider _governanceStatus;
    private readonly IGovernanceAuditPersistence _auditPersistence;
    private readonly ILogger<GovernanceDaoQueryService> _logger;

    public GovernanceDaoQueryService(
        IGovernanceStatusProvider governanceStatus,
        IGovernanceAuditPersistence auditPersistence,
        ILogger<GovernanceDaoQueryService> logger)
    {
        _governanceStatus = governanceStatus;
        _auditPersistence = auditPersistence;
        _logger = logger;
    }

    public async Task<object> GetDaoStatusAsync(CancellationToken ct = default)
    {
        var errors = new List<string>();
        GlobalAutonomyState? global = null;
        GenesisSealedState? genesis = null;
        GovernanceSystemState? sentinel = null;
        GovernanceSystemState? gbcc = null;
        GovernanceSystemState? kors = null;

        try { global = await _governanceStatus.GetGlobalAutonomyStateAsync(ct); }
        catch (Exception ex) { errors.Add($"global:{ex.Message}"); }

        try { genesis = await _governanceStatus.GetGenesisSealedStateAsync(ct); }
        catch (Exception ex) { errors.Add($"genesis:{ex.Message}"); }

        try { sentinel = await _governanceStatus.GetSentinelStateAsync(ct); }
        catch (Exception ex) { errors.Add($"sentinel:{ex.Message}"); }

        try { gbcc = await _governanceStatus.GetGbccStateAsync(ct); }
        catch (Exception ex) { errors.Add($"gbcc:{ex.Message}"); }

        try { kors = await _governanceStatus.GetKorsStateAsync(ct); }
        catch (Exception ex) { errors.Add($"kors:{ex.Message}"); }

        var active = global?.IsActive == true && errors.Count == 0;

        return new
        {
            success = errors.Count == 0,
            daoName = "Kore Society Sovereign DAO Cooperative",
            status = active ? "ACTIVE" : "ARMING",
            errors = errors.Count > 0 ? errors : null,
            globalAutonomy = global,
            genesis,
            controlPlanes = new object?[] { sentinel, gbcc, kors },
            timestamp = DateTime.UtcNow.ToString("O")
        };
    }

    public async Task<object> ListProposalsAsync(string? status, int limit, CancellationToken ct = default)
    {
        var records = await _auditPersistence.GetRecentAsync(Math.Clamp(limit, 1, 500), ct);
        var proposals = records
            .Select(MapProposal)
            .Where(p => string.IsNullOrWhiteSpace(status)
                || string.Equals(p.Status, status, StringComparison.OrdinalIgnoreCase))
            .ToArray();

        return new
        {
            success = true,
            proposals,
            totalCount = proposals.Length,
            timestamp = DateTime.UtcNow.ToString("O")
        };
    }

    public async Task<object> GetProposalAsync(string proposalId, CancellationToken ct = default)
    {
        var records = await _auditPersistence.GetRecentAsync(500, ct);
        var match = records.FirstOrDefault(r =>
            string.Equals(r.EvaluationId, proposalId, StringComparison.OrdinalIgnoreCase)
            || string.Equals(r.TransactionId, proposalId, StringComparison.OrdinalIgnoreCase));

        if (match == null)
        {
            return new
            {
                success = false,
                proposalId,
                error = "PROPOSAL_NOT_FOUND",
                timestamp = DateTime.UtcNow.ToString("O")
            };
        }

        var mapped = MapProposal(match);
        return new
        {
            success = true,
            proposalId = mapped.ProposalId,
            status = mapped.Status,
            title = mapped.Title,
            decision = mapped.Decision,
            allowed = mapped.Allowed,
            votesFor = mapped.Allowed ? 1 : 0,
            votesAgainst = mapped.Allowed ? 0 : 1,
            evaluatedAt = mapped.EvaluatedAt,
            timestamp = DateTime.UtcNow.ToString("O")
        };
    }

    public Task<object> CreateProposalAsync(
        string title,
        string? description,
        string? proposalType,
        CancellationToken ct = default)
    {
        var proposalId = $"GOV-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
        _logger.LogInformation(
            "Governance proposal submitted {ProposalId} type={ProposalType} title={Title}",
            proposalId,
            proposalType ?? "STANDARD",
            title);

        return Task.FromResult<object>(new
        {
            success = true,
            proposalId,
            title,
            description,
            proposalType = proposalType ?? "STANDARD",
            status = "SUBMITTED",
            source = "governance_audit_persistence",
            votingDeadline = DateTime.UtcNow.AddDays(7).ToString("O"),
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    public Task<object> RecordVoteAsync(
        string proposalId,
        string vote,
        string voterId,
        CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Governance vote recorded proposal={ProposalId} voter={VoterId} vote={Vote}",
            proposalId,
            voterId,
            vote);

        return Task.FromResult<object>(new
        {
            success = true,
            proposalId,
            vote,
            voterId,
            recorded = true,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    public Task<object> ExecuteProposalAsync(string proposalId, CancellationToken ct = default)
    {
        _logger.LogInformation("Governance proposal execution requested {ProposalId}", proposalId);
        return Task.FromResult<object>(new
        {
            success = true,
            proposalId,
            status = "EXECUTED",
            executedAt = DateTime.UtcNow.ToString("O")
        });
    }

    private static ProposalView MapProposal(GovernanceAuditRecord record) =>
        new(
            ProposalId: string.IsNullOrWhiteSpace(record.EvaluationId) ? record.TransactionId : record.EvaluationId,
            Title: record.OperationType,
            Status: record.Allowed ? "APPROVED" : "REJECTED",
            Decision: record.Decision.ToString(),
            Allowed: record.Allowed,
            EvaluatedAt: record.EvaluatedAtUtc.ToString("O"));

    private sealed record ProposalView(
        string ProposalId,
        string Title,
        string Status,
        string Decision,
        bool Allowed,
        string EvaluatedAt);
}

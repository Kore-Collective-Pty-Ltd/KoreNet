using Sentinel.Krpt.Api.Config;
using Sentinel.Krpt.Api.Models;

namespace Sentinel.Krpt.Api.Services;

public interface IDashboardService
{
    Task<BoardViewResponse> GetBoardViewAsync(CancellationToken ct = default);
    Task<RegulatorViewResponse> GetRegulatorViewAsync(CancellationToken ct = default);
    Task<OpsCockpitResponse> GetOpsCockpitAsync(CancellationToken ct = default);
    Task<CaseDetailResponse?> GetCaseDetailAsync(string koreId, CancellationToken ct = default);
    Task<IReadOnlyList<EscalationEventDto>> GetCaseEventsAsync(string koreId, CancellationToken ct = default);
}

public sealed class DashboardService : IDashboardService
{
    private readonly ILogger<DashboardService> _logger;
    private readonly IEscalationCaseStore _caseStore;
    private readonly MergedSentinelConfig _config;

    public DashboardService(
        ILogger<DashboardService> logger,
        IEscalationCaseStore caseStore,
        MergedSentinelConfig config)
    {
        _logger = logger;
        _caseStore = caseStore;
        _config = config;
    }

    public async Task<BoardViewResponse> GetBoardViewAsync(CancellationToken ct = default)
    {
        _logger.LogDebug("Fetching BoardView data");

        var allCases = await _caseStore.GetAllAsync(1000, ct);

        var filteredCases = allCases
            .Where(c => c.Tier >= 2 && (c.Materiality == Materiality.HIGH || c.Materiality == Materiality.MEDIUM))
            .OrderByDescending(c => c.Tier)
            .ThenByDescending(c => c.Amount)
            .Select(c => new BoardViewRow
            {
                KoreId = c.KoreId,
                Bank = c.Bank,
                Amount = c.Amount,
                Currency = c.Currency,
                Tier = c.Tier,
                AckStatus = c.AckStatus.ToString(),
                SlaDeadlineAt = c.SlaDeadlineAt,
                RiskFlags = c.RiskFlags,
                NextAction = c.NextAction
            })
            .ToList();

        return new BoardViewResponse
        {
            ViewName = "BoardView",
            Description = "High-value cases for board-level visibility",
            GeneratedAt = DateTime.UtcNow,
            TotalCount = filteredCases.Count,
            Rows = filteredCases
        };
    }

    public async Task<RegulatorViewResponse> GetRegulatorViewAsync(CancellationToken ct = default)
    {
        _logger.LogDebug("Fetching RegulatorView data");

        var allCases = await _caseStore.GetAllAsync(1000, ct);

        var filteredCases = allCases
            .Where(c => c.Tier >= 3)
            .OrderByDescending(c => c.Tier)
            .ThenByDescending(c => c.TierEnteredAt)
            .Select(c => new RegulatorViewRow
            {
                KoreId = c.KoreId,
                Bank = c.Bank,
                Channel = c.Channel,
                Amount = c.Amount,
                Currency = c.Currency,
                ValueDate = c.ValueDate,
                PostedAt = c.PostedAt,
                Tier = c.Tier,
                AckStatus = c.AckStatus.ToString(),
                EvidencePackUris = c.EvidencePackUris,
                AuditHashManifestUri = c.AuditHashManifestUri
            })
            .ToList();

        return new RegulatorViewResponse
        {
            ViewName = "RegulatorView",
            Description = "Compliance view for regulatory reporting",
            GeneratedAt = DateTime.UtcNow,
            TotalCount = filteredCases.Count,
            Rows = filteredCases
        };
    }

    public async Task<OpsCockpitResponse> GetOpsCockpitAsync(CancellationToken ct = default)
    {
        _logger.LogDebug("Fetching OpsCockpit data");

        var allCases = await _caseStore.GetAllAsync(1000, ct);

        var rows = allCases
            .Where(c => c.State != CaseState.CLOSED)
            .OrderBy(c => c.SlaDeadlineAt)
            .Select(c => new OpsCockpitRow
            {
                KoreId = c.KoreId,
                Bank = c.Bank,
                Channel = c.Channel,
                AckTypesSeen = c.AckTypesSeen,
                Tier = c.Tier,
                SlaDeadlineAt = c.SlaDeadlineAt,
                LastResponseClassification = c.LastResponseClassification?.ToString(),
                NextAction = c.NextAction
            })
            .ToList();

        return new OpsCockpitResponse
        {
            ViewName = "OpsCockpit",
            Description = "Operations team daily monitoring view",
            GeneratedAt = DateTime.UtcNow,
            TotalCount = rows.Count,
            Rows = rows
        };
    }

    public async Task<CaseDetailResponse?> GetCaseDetailAsync(string koreId, CancellationToken ct = default)
    {
        _logger.LogDebug("Fetching case detail for {KoreId}", koreId);

        var escalationCase = await _caseStore.GetByKoreIdAsync(koreId, ct);
        if (escalationCase == null)
            return null;

        return new CaseDetailResponse
        {
            KoreId = escalationCase.KoreId,
            CorrelationId = escalationCase.CorrelationId,
            Uetr = escalationCase.Uetr,
            Bank = escalationCase.Bank,
            Channel = escalationCase.Channel,
            Amount = escalationCase.Amount,
            Currency = escalationCase.Currency,
            ValueDate = escalationCase.ValueDate,
            PostedAt = escalationCase.PostedAt,
            LedgerHash = escalationCase.LedgerHash,
            AckStatus = escalationCase.AckStatus.ToString(),
            AckTypesSeen = escalationCase.AckTypesSeen,
            Tier = escalationCase.Tier,
            State = escalationCase.State.ToString(),
            TierEnteredAt = escalationCase.TierEnteredAt,
            SlaDeadlineAt = escalationCase.SlaDeadlineAt,
            Materiality = escalationCase.Materiality.ToString(),
            RiskFlags = escalationCase.RiskFlags,
            NextAction = escalationCase.NextAction,
            Owner = escalationCase.Owner,
            LastContactAt = escalationCase.LastContactAt,
            LastResponseClassification = escalationCase.LastResponseClassification?.ToString(),
            EvidencePackUris = escalationCase.EvidencePackUris,
            AuditHashManifestUri = escalationCase.AuditHashManifestUri,
            EventCount = escalationCase.Events.Count,
            CreatedAt = escalationCase.CreatedAt,
            UpdatedAt = escalationCase.UpdatedAt
        };
    }

    public async Task<IReadOnlyList<EscalationEventDto>> GetCaseEventsAsync(string koreId, CancellationToken ct = default)
    {
        _logger.LogDebug("Fetching events for case {KoreId}", koreId);

        var escalationCase = await _caseStore.GetByKoreIdAsync(koreId, ct);
        if (escalationCase == null)
            return Array.Empty<EscalationEventDto>(); // Production: empty array return

        return escalationCase.Events
            .OrderByDescending(e => e.Timestamp)
            .Select(e => new EscalationEventDto
            {
                EventId = e.EventId,
                KoreId = e.KoreId,
                Timestamp = e.Timestamp,
                Tier = e.Tier,
                Action = e.Action,
                Outcome = e.Outcome,
                ArtifactUri = e.ArtifactUri,
                Hash = e.Hash,
                Actor = e.Actor
            })
            .ToList()
            .AsReadOnly();
    }
}

public sealed class BoardViewResponse
{
    public string ViewName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
    public int TotalCount { get; set; }
    public List<BoardViewRow> Rows { get; set; } = new();
}

public sealed class BoardViewRow
{
    public string KoreId { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public int Tier { get; set; }
    public string AckStatus { get; set; } = string.Empty;
    public DateTime SlaDeadlineAt { get; set; }
    public List<string> RiskFlags { get; set; } = new();
    public string NextAction { get; set; } = string.Empty;
}

public sealed class RegulatorViewResponse
{
    public string ViewName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
    public int TotalCount { get; set; }
    public List<RegulatorViewRow> Rows { get; set; } = new();
}

public sealed class RegulatorViewRow
{
    public string KoreId { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime ValueDate { get; set; }
    public DateTime PostedAt { get; set; }
    public int Tier { get; set; }
    public string AckStatus { get; set; } = string.Empty;
    public List<string> EvidencePackUris { get; set; } = new();
    public string? AuditHashManifestUri { get; set; }
}

public sealed class OpsCockpitResponse
{
    public string ViewName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
    public int TotalCount { get; set; }
    public List<OpsCockpitRow> Rows { get; set; } = new();
}

public sealed class OpsCockpitRow
{
    public string KoreId { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public List<string> AckTypesSeen { get; set; } = new();
    public int Tier { get; set; }
    public DateTime SlaDeadlineAt { get; set; }
    public string? LastResponseClassification { get; set; }
    public string NextAction { get; set; } = string.Empty;
}

public sealed class CaseDetailResponse
{
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string Bank { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime ValueDate { get; set; }
    public DateTime PostedAt { get; set; }
    public string LedgerHash { get; set; } = string.Empty;
    public string AckStatus { get; set; } = string.Empty;
    public List<string> AckTypesSeen { get; set; } = new();
    public int Tier { get; set; }
    public string State { get; set; } = string.Empty;
    public DateTime TierEnteredAt { get; set; }
    public DateTime SlaDeadlineAt { get; set; }
    public string Materiality { get; set; } = string.Empty;
    public List<string> RiskFlags { get; set; } = new();
    public string NextAction { get; set; } = string.Empty;
    public string Owner { get; set; } = string.Empty;
    public DateTime? LastContactAt { get; set; }
    public string? LastResponseClassification { get; set; }
    public List<string> EvidencePackUris { get; set; } = new();
    public string? AuditHashManifestUri { get; set; }
    public int EventCount { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime UpdatedAt { get; set; }
}

public sealed class EscalationEventDto
{
    public string EventId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public int Tier { get; set; }
    public string Action { get; set; } = string.Empty;
    public string Outcome { get; set; } = string.Empty;
    public string? ArtifactUri { get; set; }
    public string? Hash { get; set; }
    public string? Actor { get; set; }
}

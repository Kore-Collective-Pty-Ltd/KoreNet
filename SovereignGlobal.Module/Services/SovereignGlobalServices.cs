using SovereignGlobal.Module.Models;
using System.Collections.Concurrent;

namespace SovereignGlobal.Module.Services;

public interface IUnResolutionService
{
    Task<UnResolution> FileResolutionAsync(UnResolution resolution, CancellationToken ct);
    Task<UnResolution?> GetResolutionAsync(string resolutionId, CancellationToken ct);
    Task<IReadOnlyList<UnResolution>> GetAllAsync(CancellationToken ct);
    Task<UnResolution> SetAlignmentAsync(string resolutionId, string alignment, CancellationToken ct);
}

public interface IImfDebtService
{
    Task<ImfDebtRecord> RecordDebtAsync(ImfDebtRecord record, CancellationToken ct);
    Task<ImfDebtRecord?> GetRecordAsync(string recordId, CancellationToken ct);
    Task<ImfDebtRecord?> GetByNationAsync(string nationCode, CancellationToken ct);
}

public interface IBisAlignmentService
{
    Task<BisAlignment> AssessAlignmentAsync(BisAlignment alignment, CancellationToken ct);
    Task<BisAlignment?> GetAlignmentAsync(string alignmentId, CancellationToken ct);
    Task<IReadOnlyList<BisAlignment>> GetByNationAsync(string nationCode, CancellationToken ct);
}

public interface ICentralBankInteropService
{
    Task<CentralBankInteropRequest> InitiateInteropAsync(CentralBankInteropRequest request, CancellationToken ct);
    Task<CentralBankInteropRequest?> GetInteropAsync(string interopId, CancellationToken ct);
    Task<CentralBankInteropRequest> SettleInteropAsync(string interopId, CancellationToken ct);
}

public sealed class UnResolutionService : IUnResolutionService
{
    private readonly ILogger<UnResolutionService> _logger;
    private readonly ConcurrentDictionary<string, UnResolution> _resolutions = new();

    public UnResolutionService(ILogger<UnResolutionService> logger) => _logger = logger;

    public Task<UnResolution> FileResolutionAsync(UnResolution resolution, CancellationToken ct)
    {
        var filed = resolution with { CorrelationId = Guid.NewGuid().ToString("N"), FiledAt = DateTimeOffset.UtcNow, Status = "FILED" };
        _resolutions[resolution.ResolutionId] = filed;
        _logger.LogInformation("{\"event\":\"sovereign.un.resolution.filed\",\"correlationId\":\"{CorrelationId}\",\"resolutionId\":\"{ResolutionId}\",\"body\":\"{Body}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            filed.CorrelationId, resolution.ResolutionId, resolution.Body, DateTimeOffset.UtcNow);
        return Task.FromResult(filed);
    }

    public Task<UnResolution?> GetResolutionAsync(string resolutionId, CancellationToken ct) =>
        Task.FromResult(_resolutions.TryGetValue(resolutionId, out var r) ? r : null);

    public Task<IReadOnlyList<UnResolution>> GetAllAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<UnResolution>>(_resolutions.Values.ToList());

    public Task<UnResolution> SetAlignmentAsync(string resolutionId, string alignment, CancellationToken ct)
    {
        if (!_resolutions.TryGetValue(resolutionId, out var existing))
            throw new KeyNotFoundException($"SOVGLOBAL-UN-001: Resolution {resolutionId} not found.");
        var updated = existing with { KoreNetAlignment = alignment };
        _resolutions[resolutionId] = updated;
        return Task.FromResult(updated);
    }
}

public sealed class ImfDebtService : IImfDebtService
{
    private readonly ILogger<ImfDebtService> _logger;
    private readonly ConcurrentDictionary<string, ImfDebtRecord> _records = new();

    public ImfDebtService(ILogger<ImfDebtService> logger) => _logger = logger;

    public Task<ImfDebtRecord> RecordDebtAsync(ImfDebtRecord record, CancellationToken ct)
    {
        var stamped = record with { CorrelationId = Guid.NewGuid().ToString("N"), AsAt = DateTimeOffset.UtcNow };
        _records[record.RecordId] = stamped;
        _logger.LogInformation("{\"event\":\"sovereign.imf.debt.recorded\",\"correlationId\":\"{CorrelationId}\",\"nation\":\"{Nation}\",\"amount\":{Amount},\"currency\":\"{Currency}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            stamped.CorrelationId, record.MemberNationCode, record.OutstandingDebt, record.Currency, DateTimeOffset.UtcNow);
        return Task.FromResult(stamped);
    }

    public Task<ImfDebtRecord?> GetRecordAsync(string recordId, CancellationToken ct) =>
        Task.FromResult(_records.TryGetValue(recordId, out var r) ? r : null);

    public Task<ImfDebtRecord?> GetByNationAsync(string nationCode, CancellationToken ct) =>
        Task.FromResult(_records.Values.FirstOrDefault(r => r.MemberNationCode == nationCode));
}

public sealed class BisAlignmentService : IBisAlignmentService
{
    private readonly ILogger<BisAlignmentService> _logger;
    private readonly ConcurrentDictionary<string, BisAlignment> _alignments = new();

    public BisAlignmentService(ILogger<BisAlignmentService> logger) => _logger = logger;

    public Task<BisAlignment> AssessAlignmentAsync(BisAlignment alignment, CancellationToken ct)
    {
        // Auto-classify compliance based on BIS thresholds
        var status = (alignment.CapitalAdequacyRatio >= 8m && alignment.LiquidityCoverageRatio >= 100m && alignment.NetStableFundingRatio >= 100m)
            ? "COMPLIANT" : "NON_COMPLIANT";

        var assessed = alignment with { ComplianceStatus = status, CorrelationId = Guid.NewGuid().ToString("N"), AssessedAt = DateTimeOffset.UtcNow };
        _alignments[alignment.AlignmentId] = assessed;

        _logger.LogInformation("{\"event\":\"sovereign.bis.alignment.assessed\",\"correlationId\":\"{CorrelationId}\",\"nation\":\"{Nation}\",\"framework\":\"{Framework}\",\"status\":\"{Status}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            assessed.CorrelationId, alignment.NationCode, alignment.Framework, status, DateTimeOffset.UtcNow);

        return Task.FromResult(assessed);
    }

    public Task<BisAlignment?> GetAlignmentAsync(string alignmentId, CancellationToken ct) =>
        Task.FromResult(_alignments.TryGetValue(alignmentId, out var a) ? a : null);

    public Task<IReadOnlyList<BisAlignment>> GetByNationAsync(string nationCode, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<BisAlignment>>(
            _alignments.Values.Where(a => a.NationCode == nationCode).ToList());
}

public sealed class CentralBankInteropService : ICentralBankInteropService
{
    private readonly ILogger<CentralBankInteropService> _logger;
    private readonly ConcurrentDictionary<string, CentralBankInteropRequest> _requests = new();

    public CentralBankInteropService(ILogger<CentralBankInteropService> logger) => _logger = logger;

    public Task<CentralBankInteropRequest> InitiateInteropAsync(CentralBankInteropRequest request, CancellationToken ct)
    {
        var stamped = request with { CorrelationId = Guid.NewGuid().ToString("N"), Status = "PENDING", RequestedAt = DateTimeOffset.UtcNow };
        _requests[request.InteropId] = stamped;
        _logger.LogInformation("{\"event\":\"sovereign.centralbank.interop.initiated\",\"correlationId\":\"{CorrelationId}\",\"type\":\"{Type}\",\"from\":\"{From}\",\"to\":\"{To}\",\"amount\":{Amount},\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            stamped.CorrelationId, request.InteropType, request.OriginatingNationCode, request.DestinationNationCode, request.Amount, DateTimeOffset.UtcNow);
        return Task.FromResult(stamped);
    }

    public Task<CentralBankInteropRequest?> GetInteropAsync(string interopId, CancellationToken ct) =>
        Task.FromResult(_requests.TryGetValue(interopId, out var r) ? r : null);

    public Task<CentralBankInteropRequest> SettleInteropAsync(string interopId, CancellationToken ct)
    {
        if (!_requests.TryGetValue(interopId, out var existing))
            throw new KeyNotFoundException($"SOVGLOBAL-CB-001: Interop {interopId} not found.");
        var settled = existing with { Status = "SETTLED", SettledAt = DateTimeOffset.UtcNow };
        _requests[interopId] = settled;
        return Task.FromResult(settled);
    }
}

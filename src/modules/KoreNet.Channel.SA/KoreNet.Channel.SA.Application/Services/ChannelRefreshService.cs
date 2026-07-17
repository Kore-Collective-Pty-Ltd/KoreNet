using KoreNet.Channel.SA.Core.Entities;
using KoreNet.Channel.SA.Core.Enums;
using KoreNet.Channel.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Channel.SA.Application.Services;

public interface IChannelRefreshService
{
    Task<ChannelRefreshResult> RefreshAsync(Guid tenantId, Guid? transactionId, string actor, CancellationToken ct = default);
    Task<IReadOnlyList<ChannelSyncLog>> GetSyncStatusAsync(Guid? transactionId, CancellationToken ct = default);
}

public sealed record ChannelRefreshResult
{
    public bool Success { get; init; }
    public string Details { get; init; } = string.Empty;
    public DateTime RefreshedAt { get; init; } = DateTime.UtcNow;
}

public sealed class ChannelRefreshService : IChannelRefreshService
{
    private readonly IChannelSyncLogRepository _syncLogRepo;
    private readonly ILogger<ChannelRefreshService> _logger;

    public ChannelRefreshService(IChannelSyncLogRepository syncLogRepo, ILogger<ChannelRefreshService> logger)
    {
        _syncLogRepo = syncLogRepo;
        _logger = logger;
    }

    public async Task<ChannelRefreshResult> RefreshAsync(Guid tenantId, Guid? transactionId, string actor, CancellationToken ct = default)
    {
        _logger.LogInformation("Channel refresh requested by {Actor} for tenant {TenantId}", actor, tenantId);

        if (transactionId.HasValue)
        {
            var log = ChannelSyncLog.Create(tenantId, transactionId.Value, ChannelType.ApiBalance,
                ChannelSyncState.RefreshRequested, "{}", actor);
            await _syncLogRepo.AddAsync(log, ct);
        }

        return new ChannelRefreshResult
        {
            Success = true,
            Details = "Internal cache refresh requested successfully. This is a safe internal operation only."
        };
    }

    public async Task<IReadOnlyList<ChannelSyncLog>> GetSyncStatusAsync(Guid? transactionId, CancellationToken ct = default)
    {
        if (transactionId.HasValue)
            return await _syncLogRepo.GetByTransactionIdAsync(transactionId.Value, ct);
        return Array.Empty<ChannelSyncLog>();
    }
}

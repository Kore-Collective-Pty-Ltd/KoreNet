using Fabric.Data.Entities.CorePlatform;
using KoreNet.API.Models;
using KoreNet.API.Services.CorePlatform;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Services;

public sealed class LazyRailsProvisioningService : IRailsProvisioningService
{
    private readonly IServiceProvider _serviceProvider;

    public LazyRailsProvisioningService(IServiceProvider serviceProvider)
    {
        _serviceProvider = serviceProvider;
    }

    private RailsProvisioningService Inner =>
        _serviceProvider.GetRequiredService<RailsProvisioningService>();

    public Task<int> UpsertBankAgentNodesAsync(
        IEnumerable<KoreNet.API.Models.CorePlatform.BankAgentNodeRowDto> rows,
        string correlationId) =>
        Inner.UpsertBankAgentNodesAsync(rows, correlationId);

    public Task<RailProvisionEntity> ProvisionRailAsync(
        string tenantId,
        string railType,
        string railName,
        bool uipPropagation,
        bool uetrPropagation,
        bool universalLedgerMapping,
        bool realTimeSync,
        bool backfillSync,
        bool reconciliation,
        bool driftDetection,
        bool replay,
        bool idempotency) =>
        Inner.ProvisionRailAsync(
            tenantId,
            railType,
            railName,
            uipPropagation,
            uetrPropagation,
            universalLedgerMapping,
            realTimeSync,
            backfillSync,
            reconciliation,
            driftDetection,
            replay,
            idempotency);

    public Task<RailProvisionEntity?> GetRailAsync(string railId) =>
        Inner.GetRailAsync(railId);

    public Task<RailProvisionEntity[]> ListRailsAsync(string tenantId, string? railType = null) =>
        Inner.ListRailsAsync(tenantId, railType);

    public Task<RailProvisionEntity> ActivateRailAsync(string railId) =>
        Inner.ActivateRailAsync(railId);

    public Task<RailProvisionEntity> DeactivateRailAsync(string railId) =>
        Inner.DeactivateRailAsync(railId);
}

public sealed class LazyRailsSyncService : IRailsSyncService
{
    private readonly IServiceProvider _serviceProvider;

    public LazyRailsSyncService(IServiceProvider serviceProvider)
    {
        _serviceProvider = serviceProvider;
    }

    private RailsSyncService Inner =>
        _serviceProvider.GetRequiredService<RailsSyncService>();

    public Task<RailSyncResult> ExecuteSyncAsync(string railId, string syncType, bool force) =>
        Inner.ExecuteSyncAsync(railId, syncType, force);

    public Task<RailSyncResult> ExecuteReconciliationAsync(string railId) =>
        Inner.ExecuteReconciliationAsync(railId);

    public Task<RailSyncResult> DetectDriftAsync(string railId) =>
        Inner.DetectDriftAsync(railId);

    public Task<RailSyncResult> ReplayEventsAsync(string railId, DateTime from, DateTime to) =>
        Inner.ReplayEventsAsync(railId, from, to);
}

public sealed class LazyUllBroadcastOrchestrator : IUllBroadcastOrchestrator
{
    private readonly IServiceProvider _serviceProvider;

    public LazyUllBroadcastOrchestrator(IServiceProvider serviceProvider)
    {
        _serviceProvider = serviceProvider;
    }

    private UllBroadcastOrchestrator Inner =>
        _serviceProvider.GetRequiredService<UllBroadcastOrchestrator>();

    public Task<UllBroadcastResult> BroadcastAsync(UllBroadcastRequest request, CancellationToken ct = default) =>
        Inner.BroadcastAsync(request, ct);
}
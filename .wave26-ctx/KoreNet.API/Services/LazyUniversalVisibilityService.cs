using Common.Fabric.Models;
using Common.Fabric.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Services;

public sealed class LazyUniversalVisibilityService : IUniversalVisibilityService
{
    private readonly IServiceProvider _serviceProvider;

    public LazyUniversalVisibilityService(IServiceProvider serviceProvider)
    {
        _serviceProvider = serviceProvider;
    }

    private UniversalVisibilityService Inner =>
        _serviceProvider.GetRequiredService<UniversalVisibilityService>();

    public Task<VisibilityDashboardData> GetSystemDashboardAsync(CancellationToken ct = default) =>
        Inner.GetSystemDashboardAsync(ct);

    public Task<EscrowVisibilityData> GetEscrowVisibilityAsync(string escrowId, CancellationToken ct = default) =>
        Inner.GetEscrowVisibilityAsync(escrowId, ct);

    public Task<SettlementTrackingData> TrackSettlementAsync(string settlementId, CancellationToken ct = default) =>
        Inner.TrackSettlementAsync(settlementId, ct);

    public Task<List<AlertData>> GetActiveAlertsAsync(global::Common.Fabric.Services.AlertSeverity? severity = null, CancellationToken ct = default) =>
        Inner.GetActiveAlertsAsync(severity, ct);

    public Task<ComplianceVisibilityData> GetComplianceVisibilityAsync(CancellationToken ct = default) =>
        Inner.GetComplianceVisibilityAsync(ct);

    public Task<TransactionFlowData> TraceTransactionFlowAsync(string transactionId, CancellationToken ct = default) =>
        Inner.TraceTransactionFlowAsync(transactionId, ct);

    public Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default) =>
        Inner.GetSystemHealthAsync(ct);

    public Task BroadcastOperationAsync(string operation, Dictionary<string, object> parameters) =>
        Inner.BroadcastOperationAsync(operation, parameters);

    public Task<PasaRailValidationResult> ValidatePasaRailNodeDeskAsync(
        string transactionId,
        string apoState,
        CancellationToken ct = default) =>
        Inner.ValidatePasaRailNodeDeskAsync(transactionId, apoState, ct);
}
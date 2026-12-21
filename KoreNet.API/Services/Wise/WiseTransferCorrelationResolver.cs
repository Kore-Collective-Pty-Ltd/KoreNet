using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Services.Wise;

/// <summary>
/// Looks the Wise transfer id up as <c>TreasuryTransfers.ProviderReference</c>,
/// which <c>WiseRailProvider</c> stores on dispatch.
/// </summary>
public sealed class TreasuryTransferWiseCorrelationResolver : IWiseTransferCorrelationResolver
{
    private readonly IServiceScopeFactory _scopeFactory;

    public TreasuryTransferWiseCorrelationResolver(IServiceScopeFactory scopeFactory) => _scopeFactory = scopeFactory;

    public async Task<string?> ResolveAsync(string wiseTransferId, CancellationToken ct = default)
    {
        using var scope = _scopeFactory.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        return await db.TreasuryTransfers.AsNoTracking()
            .Where(t => t.ProviderReference == wiseTransferId && t.Provider != null && t.Provider.ToUpper() == "WISE")
            .Select(t => t.TransferId)
            .FirstOrDefaultAsync(ct);
    }
}

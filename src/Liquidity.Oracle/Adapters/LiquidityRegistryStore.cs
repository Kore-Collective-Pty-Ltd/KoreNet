using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Liquidity.Oracle.Adapters;

/// <summary>
/// Durable per-source registry used by the seeded liquidity adapters —
/// replaces the static ConcurrentDictionary registries that evaporated on
/// pod restart. Adapters are singletons so the store resolves a scoped
/// FabricDbContext per operation via IServiceScopeFactory.
/// </summary>
public interface ILiquidityRegistryStore
{
    Task<T?> GetAsync<T>(string source, string lookupKey, CancellationToken ct = default);
    Task PutAsync<T>(string source, string lookupKey, T payload, CancellationToken ct = default);
}

public sealed class EfLiquidityRegistryStore : ILiquidityRegistryStore
{
    private readonly IServiceScopeFactory _scopeFactory;

    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = false
    };

    public EfLiquidityRegistryStore(IServiceScopeFactory scopeFactory)
    {
        _scopeFactory = scopeFactory;
    }

    public async Task<T?> GetAsync<T>(string source, string lookupKey, CancellationToken ct = default)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        var row = await db.LiquiditySourceRegistries.FindAsync(
            new object[] { source, lookupKey }, ct);

        if (row == null)
        {
            return default;
        }

        return JsonSerializer.Deserialize<T>(row.PayloadJson, JsonOptions);
    }

    public async Task PutAsync<T>(string source, string lookupKey, T payload, CancellationToken ct = default)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        var json = JsonSerializer.Serialize(payload, JsonOptions);
        var now = DateTime.UtcNow;

        var row = await db.LiquiditySourceRegistries.FindAsync(
            new object[] { source, lookupKey }, ct);

        if (row == null)
        {
            db.LiquiditySourceRegistries.Add(new LiquiditySourceRegistryEntity
            {
                Source = source,
                LookupKey = lookupKey,
                PayloadJson = json,
                CreatedAtUtc = now,
                UpdatedAtUtc = now
            });
        }
        else
        {
            row.PayloadJson = json;
            row.UpdatedAtUtc = now;
        }

        await db.SaveChangesAsync(ct);
    }
}

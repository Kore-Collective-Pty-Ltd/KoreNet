using System.Text.Json;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Services;

/// <summary>Applies fabric migrations and upserts code-registered action descriptors into kwf.Actions.</summary>
public static class RegistrySync
{
    public static async Task InitialiseAsync(IServiceProvider services, CancellationToken ct)
    {
        using var scope = services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var registry = scope.ServiceProvider.GetRequiredService<FabricActionRegistry>();
        var clock = scope.ServiceProvider.GetRequiredService<TimeProvider>();
        await db.Database.MigrateAsync(ct);

        var now = clock.GetUtcNow();
        foreach (var action in registry.All)
        {
            var d = action.Descriptor;
            var json = JsonSerializer.Serialize(d, FabricJson.Options);
            var row = await db.Actions.FirstOrDefaultAsync(a => a.Key == d.Key, ct);
            if (row is null)
            {
                db.Actions.Add(new ActionRegistration
                {
                    Key = d.Key, Version = d.Version, DisplayName = d.DisplayName, Category = d.Category,
                    DescriptorJson = json, Enabled = true, RegisteredAt = now, UpdatedAt = now, UpdatedBy = "system",
                });
            }
            else if (row.DescriptorJson != json)
            {
                row.Version = d.Version;
                row.DisplayName = d.DisplayName;
                row.Category = d.Category;
                row.DescriptorJson = json;
                row.UpdatedAt = now;
            }
        }
        await db.Nonces.Where(n => n.ExpiresAt < now).ExecuteDeleteAsync(ct);
        await db.SaveChangesAsync(ct);
    }
}

using KoreWorkflow.Fabric.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Services;

/// <summary>Reports each runtime dependency as ready/configured or the exact setting still required to activate it.</summary>
public sealed class FabricReadiness(IConfiguration config, FabricEventOptions events)
{
    public async Task<(bool Ready, IReadOnlyDictionary<string, string> Dependencies)> CheckAsync(FabricDbContext db, CancellationToken ct)
    {
        var dbOk = await db.Database.CanConnectAsync(ct);
        var dependencies = new Dictionary<string, string>
        {
            ["mssql"] = dbOk ? "ready" : "unreachable",
            ["eventBus"] = events.Configured ? "configured" : "activation-required: Fabric:Events:ServiceBusNamespace",
            ["jwt"] = string.IsNullOrWhiteSpace(config["Fabric:Auth:Jwt:Authority"]) ? "activation-required: Fabric:Auth:Jwt:Authority" : "configured",
            ["lick"] = string.IsNullOrWhiteSpace(config["Fabric:Auth:LickHmacKey"]) ? "activation-required: Fabric:Auth:LickHmacKey" : "configured",
            ["teams"] = config.GetSection("Fabric:Teams:Channels").GetChildren().Any(c => !string.IsNullOrWhiteSpace(c.Value))
                ? "configured" : "activation-required: Fabric:Teams:Channels:<alias>",
        };
        return (dbOk, dependencies);
    }
}

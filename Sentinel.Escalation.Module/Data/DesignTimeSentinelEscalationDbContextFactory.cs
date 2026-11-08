using System;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Escalation.Module.Data;

/// <summary>
/// Design-time factory — the Sentinel family now shares FabricDbContext
/// (SQL Server). Used only by EF tooling.
/// </summary>
public class DesignTimeSentinelEscalationDbContextFactory : IDesignTimeDbContextFactory<FabricDbContext>
{
    public FabricDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                 ?? "Server=localhost;Database=fabric_design;User Id=sa;Password=design-time-only;Encrypt=False;TrustServerCertificate=True";
        var opts = new DbContextOptionsBuilder<FabricDbContext>()
            .UseSqlServer(cs)
            .Options;
        return new FabricDbContext(opts);
    }
}

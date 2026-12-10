using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.SAPaymentVisibility.Module.Data;

/// <summary>
/// Design-time factory — API surface preserved; provider rewired from
/// PostgreSQL to SQL Server (shared Fabric store). Connection string comes from
/// env only; the offline fallback carries no credentials (design-time model
/// building / migrations scaffolding never opens a connection).
/// </summary>
public class DesignTimeSAPaymentVisibilityDbContextFactory : IDesignTimeDbContextFactory<SAPaymentVisibilityDbContext>
{
    public SAPaymentVisibilityDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("SAPaymentVisibility_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                 ?? "Server=localhost;Database=fabric_design;Integrated Security=True;Encrypt=False;TrustServerCertificate=True";
        var opts = new DbContextOptionsBuilder<SAPaymentVisibilityDbContext>()
            .UseSqlServer(cs)
            .Options;
        return new SAPaymentVisibilityDbContext(opts);
    }
}

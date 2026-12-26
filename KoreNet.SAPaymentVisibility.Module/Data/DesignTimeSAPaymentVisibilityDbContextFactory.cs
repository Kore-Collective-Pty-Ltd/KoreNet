using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.SAPaymentVisibility.Module.Data;

/// <summary>
/// Design-time factory — API surface preserved; provider rewired from
/// Npgsql/PostgreSQL to SQL Server (shared Fabric store).
/// </summary>
public class DesignTimeSAPaymentVisibilityDbContextFactory : IDesignTimeDbContextFactory<SAPaymentVisibilityDbContext>
{
    public SAPaymentVisibilityDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("SAPaymentVisibility_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                 ?? "Server=localhost;Database=fabric_design;User Id=sa;Password=<redacted:rotate>;Encrypt=False;TrustServerCertificate=True";
        var opts = new DbContextOptionsBuilder<SAPaymentVisibilityDbContext>()
            .UseSqlServer(cs)
            .Options;
        return new SAPaymentVisibilityDbContext(opts);
    }
}

using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Clearing.SA.Infrastructure.Persistence;

public class DesignTimeClearingDbContextFactory : IDesignTimeDbContextFactory<ClearingDbContext>
{
    public ClearingDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Clearing_SA_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_clearing;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<ClearingDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new ClearingDbContext(opts);
    }
}

using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Cases.Infrastructure.Persistence;

public class DesignTimeCasesDbContextFactory : IDesignTimeDbContextFactory<CasesDbContext>
{
    public CasesDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Cases_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_cases;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<CasesDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new CasesDbContext(opts);
    }
}

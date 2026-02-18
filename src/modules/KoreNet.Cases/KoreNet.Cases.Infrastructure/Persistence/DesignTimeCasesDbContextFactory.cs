using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Cases.Infrastructure.Persistence;

public class DesignTimeCasesDbContextFactory : IDesignTimeDbContextFactory<CasesDbContext>
{
    public CasesDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Cases_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set Cases_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.")POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<CasesDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new CasesDbContext(opts);
    }
}

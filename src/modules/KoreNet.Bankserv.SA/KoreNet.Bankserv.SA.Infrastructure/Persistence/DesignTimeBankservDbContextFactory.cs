using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Bankserv.SA.Infrastructure.Persistence;

public class DesignTimeBankservDbContextFactory : IDesignTimeDbContextFactory<BankservDbContext>
{
    public BankservDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Bankserv_SA_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_bankserv;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<BankservDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new BankservDbContext(opts);
    }
}

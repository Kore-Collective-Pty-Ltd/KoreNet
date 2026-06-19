using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Bankserv.SA.Infrastructure.Persistence;

public class DesignTimeBankservDbContextFactory : IDesignTimeDbContextFactory<BankservDbContext>
{
    public BankservDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Bankserv_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set Bankserv_SA_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
        var opts = new DbContextOptionsBuilder<BankservDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new BankservDbContext(opts);
    }
}

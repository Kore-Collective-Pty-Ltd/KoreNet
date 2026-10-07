using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.Bankserv.SA.Infrastructure.Persistence;

public class DesignTimeBankservDbContextFactory : IDesignTimeDbContextFactory<BankservDbContext>
{
    public BankservDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Bankserv_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set Bankserv_SA_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        var opts = new DbContextOptionsBuilder<BankservDbContext>()
            .UseKoreDb(cs)
            .Options;
        return new BankservDbContext(opts);
    }
}

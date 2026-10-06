using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.Cases.Infrastructure.Persistence;

public class DesignTimeCasesDbContextFactory : IDesignTimeDbContextFactory<CasesDbContext>
{
    public CasesDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Cases_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set Cases_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        var opts = new DbContextOptionsBuilder<CasesDbContext>()
            .UseKoreDb(cs)
            .Options;
        return new CasesDbContext(opts);
    }
}

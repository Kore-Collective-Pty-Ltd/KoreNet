using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.SAPaymentVisibility.Module.Data;

public class DesignTimeSAPaymentVisibilityDbContextFactory : IDesignTimeDbContextFactory<SAPaymentVisibilityDbContext>
{
    public SAPaymentVisibilityDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("SAPaymentVisibility_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set SAPaymentVisibility_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        var opts = new DbContextOptionsBuilder<SAPaymentVisibilityDbContext>()
            .UseKoreDb(cs)
            .Options;
        return new SAPaymentVisibilityDbContext(opts);
    }
}

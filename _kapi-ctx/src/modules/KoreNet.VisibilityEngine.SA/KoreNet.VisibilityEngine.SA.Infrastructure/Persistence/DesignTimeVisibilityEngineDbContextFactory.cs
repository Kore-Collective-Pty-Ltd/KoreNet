using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;

public class DesignTimeVisibilityEngineDbContextFactory : IDesignTimeDbContextFactory<VisibilityEngineDbContext>
{
    public VisibilityEngineDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("VisibilityEngine_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set VisibilityEngine_SA_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING for EF migrations.");
        var opts = new DbContextOptionsBuilder<VisibilityEngineDbContext>()
            .UseKoreDb(cs)
            .Options;
        return new VisibilityEngineDbContext(opts);
    }
}

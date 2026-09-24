using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;

public class DesignTimeVisibilityEngineDbContextFactory : IDesignTimeDbContextFactory<VisibilityEngineDbContext>
{
    public VisibilityEngineDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("VisibilityEngine_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set VisibilityEngine_SA_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
        var opts = new DbContextOptionsBuilder<VisibilityEngineDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new VisibilityEngineDbContext(opts);
    }
}

using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;

public class DesignTimeVisibilityEngineDbContextFactory : IDesignTimeDbContextFactory<VisibilityEngineDbContext>
{
    public VisibilityEngineDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("VisibilityEngine_SA_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_visibility;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<VisibilityEngineDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new VisibilityEngineDbContext(opts);
    }
}

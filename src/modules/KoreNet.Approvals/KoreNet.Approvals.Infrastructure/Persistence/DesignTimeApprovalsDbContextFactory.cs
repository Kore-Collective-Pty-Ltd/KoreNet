using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Approvals.Infrastructure.Persistence;

public class DesignTimeApprovalsDbContextFactory : IDesignTimeDbContextFactory<ApprovalsDbContext>
{
    public ApprovalsDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Approvals_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_approvals;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<ApprovalsDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new ApprovalsDbContext(opts);
    }
}

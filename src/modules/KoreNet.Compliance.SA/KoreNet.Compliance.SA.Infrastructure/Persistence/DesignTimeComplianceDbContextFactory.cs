using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Compliance.SA.Infrastructure.Persistence;

public class DesignTimeComplianceDbContextFactory : IDesignTimeDbContextFactory<ComplianceDbContext>
{
    public ComplianceDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Compliance_SA_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_compliance;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<ComplianceDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new ComplianceDbContext(opts);
    }
}

using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Compliance.SA.Infrastructure.Persistence;

public class DesignTimeComplianceDbContextFactory : IDesignTimeDbContextFactory<ComplianceDbContext>
{
    public ComplianceDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Compliance_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set Compliance_SA_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.")POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<ComplianceDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new ComplianceDbContext(opts);
    }
}

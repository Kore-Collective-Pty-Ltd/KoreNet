using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace GSSC.Module.Data
{
    public class DesignTimeGSSCDbContextFactory : IDesignTimeDbContextFactory<GSSCDbContext>
    {
        public GSSCDbContext CreateDbContext(string[] args)
        {
            var cs = Environment.GetEnvironmentVariable("GSSC_DB_CONNECTION")
                     ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_gssc;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
            var opts = new DbContextOptionsBuilder<GSSCDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new GSSCDbContext(opts);
        }
    }
}

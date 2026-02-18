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
                     ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                     ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set GSSC_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
            var opts = new DbContextOptionsBuilder<GSSCDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new GSSCDbContext(opts);
        }
    }
}

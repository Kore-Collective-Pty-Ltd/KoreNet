using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Fabric.Data.Data
{
    public class DesignTimeFabricDbContextFactory : IDesignTimeDbContextFactory<FabricDbContext>
    {
        public FabricDbContext CreateDbContext(string[] args)
        {
            // Always use Azure SQL / SQL Server
            var cs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION")
                     ?? Environment.GetEnvironmentVariable("SQL_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                     ?? "Server=localhost;Database=fabric_design;User Id=sa;Password=<redacted:rotate>;Encrypt=False;TrustServerCertificate=True";
            var opts = new DbContextOptionsBuilder<FabricDbContext>()
                .UseSqlServer(cs)
                .Options;
            return new FabricDbContext(opts);
        }
    }
}

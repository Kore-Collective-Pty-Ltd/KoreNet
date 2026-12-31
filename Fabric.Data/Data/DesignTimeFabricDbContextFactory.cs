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
                // The model carries one split owned-collection FK (AgeingBucket,
                // owned type in KoreNet.Ledger.Core) whose delete-behavior
                // representation does not round-trip through EF scaffolding: the
                // snapshot and model can never compare equal, so
                // PendingModelChangesWarning fires forever regardless of how many
                // convergence migrations are applied. The warning is escalated to
                // an error by the tooling and would block 'database update'
                // entirely. Suppressed here (design-time only) with the drift
                // detection left to the migration runner's scaffold inspection.
                .ConfigureWarnings(w => w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning))
                .Options;
            return new FabricDbContext(opts);
        }
    }
}

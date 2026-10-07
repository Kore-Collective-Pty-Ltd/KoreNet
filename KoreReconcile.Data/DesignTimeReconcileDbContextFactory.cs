using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreReconcile.Data;

public class DesignTimeReconcileDbContextFactory : IDesignTimeDbContextFactory<ReconcileDbContext>
{
    public ReconcileDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<ReconcileDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("RECONCILE_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        return new ReconcileDbContext(optionsBuilder.Options);
    }
}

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
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set POSTGRES_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        return new ReconcileDbContext(optionsBuilder.Options);
    }
}

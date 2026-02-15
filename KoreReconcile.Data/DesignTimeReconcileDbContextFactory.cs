using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreReconcile.Data;

public class DesignTimeReconcileDbContextFactory : IDesignTimeDbContextFactory<ReconcileDbContext>
{
    public ReconcileDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<ReconcileDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("RECONCILE_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_reconcile;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString);
        return new ReconcileDbContext(optionsBuilder.Options);
    }
}

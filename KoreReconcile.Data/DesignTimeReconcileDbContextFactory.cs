using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreReconcile.Data;

public class DesignTimeReconcileDbContextFactory : IDesignTimeDbContextFactory<ReconcileDbContext>
{
    public ReconcileDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<ReconcileDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("RECONCILE_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "Host=" + (Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com") + ";Database=" + (Environment.GetEnvironmentVariable("POSTGRES_DB") ?? "korenet_fabric") + ";Username=" + (Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin") + ";Password=" + (Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "") + ";Ssl Mode=Require";
        optionsBuilder.UseNpgsql(connectionString);
        return new ReconcileDbContext(optionsBuilder.Options);
    }
}

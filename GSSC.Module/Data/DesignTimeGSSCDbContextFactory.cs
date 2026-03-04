using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace GSSC.Module.Data;

public class DesignTimeGSSCDbContextFactory : IDesignTimeDbContextFactory<GSSCDbContext>
{
    public GSSCDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<GSSCDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("GSSC_DB_CONNECTION_STRING")
            ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_gssc;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        optionsBuilder.UseNpgsql(connectionString, npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "gssc");
        });
        return new GSSCDbContext(optionsBuilder.Options);
    }
}

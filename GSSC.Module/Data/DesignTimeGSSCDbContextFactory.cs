using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace GSSC.Module.Data;

public class DesignTimeGSSCDbContextFactory : IDesignTimeDbContextFactory<GSSCDbContext>
{
    public GSSCDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<GSSCDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("GSSC_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException("Set GSSC_DB_CONNECTION_STRING or POSTGRES_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "gssc");
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "gssc");
        });
        return new GSSCDbContext(optionsBuilder.Options);
    }
}

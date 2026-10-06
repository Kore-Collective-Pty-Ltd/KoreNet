using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace FX.Module.Data;

/// <summary>Design-time factory so `dotnet ef migrations` can build the model without the app host.</summary>
public class DesignTimeFXDbContextFactory : IDesignTimeDbContextFactory<FXDbContext>
{
    public FXDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<FXDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("FX_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "Set FX_DB_CONNECTION_STRING or POSTGRES_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "fx");
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "fx");
        });
        return new FXDbContext(optionsBuilder.Options);
    }
}

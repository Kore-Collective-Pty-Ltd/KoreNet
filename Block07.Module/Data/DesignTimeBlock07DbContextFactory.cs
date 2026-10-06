using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Block07.Module.Data;

/// <summary>Design-time factory so `dotnet ef migrations` can build the model without the app host.</summary>
public class DesignTimeBlock07DbContextFactory : IDesignTimeDbContextFactory<Block07DbContext>
{
    public Block07DbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<Block07DbContext>();
        var connectionString = Environment.GetEnvironmentVariable("BLOCK07_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "Set BLOCK07_DB_CONNECTION_STRING or POSTGRES_CONNECTION_STRING for EF migrations; " +
                "under the sqlserver provider set KORENET_SQL_CONNECTION_STRING or KORENET_SQL_SERVER_CONNECTION_STRING.");
        optionsBuilder.UseKoreDb(connectionString, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "block07");
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "block07");
        });
        return new Block07DbContext(optionsBuilder.Options);
    }
}

using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace ALIE.Module.Data;

/// <summary>Design-time factory so `dotnet ef migrations` can build the model without the app host.</summary>
public sealed class DesignTimeAlieDbContextFactory : IDesignTimeDbContextFactory<AlieDbContext>
{
    public AlieDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<AlieDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("ALIE_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "Set ALIE_DB_CONNECTION_STRING for EF migrations; " +
                "under the sqlserver provider set KORENET_SQL_CONNECTION_STRING or KORENET_SQL_SERVER_CONNECTION_STRING.");
        optionsBuilder.UseKoreDb(connectionString, sqlserver: sqlOptions =>
        {
            sqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "alie");
        });
        return new AlieDbContext(optionsBuilder.Options);
    }
}

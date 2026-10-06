using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace CardManagementPortal.Module.Data;

/// <summary>Design-time factory so `dotnet ef migrations` can build the model without the app host.</summary>
public class DesignTimeCardManagementPortalDbContextFactory : IDesignTimeDbContextFactory<CardManagementPortalDbContext>
{
    public CardManagementPortalDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<CardManagementPortalDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("CARDMGMT_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "Set CARDMGMT_DB_CONNECTION_STRING or POSTGRES_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "cardmgmt");
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "cardmgmt");
        });
        return new CardManagementPortalDbContext(optionsBuilder.Options);
    }
}

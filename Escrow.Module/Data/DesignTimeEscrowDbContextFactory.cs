using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Escrow.Module.Data;

/// <summary>Design-time factory so `dotnet ef migrations` can build the model without the app host.</summary>
public class DesignTimeEscrowDbContextFactory : IDesignTimeDbContextFactory<EscrowDbContext>
{
    public EscrowDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<EscrowDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("ESCROW_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "Set ESCROW_DB_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString, sqlserver: sqlOptions =>
        {
            sqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "escrow");
        });
        return new EscrowDbContext(optionsBuilder.Options);
    }
}

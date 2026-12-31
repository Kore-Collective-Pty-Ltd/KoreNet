using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.PostGenesisVerification.Infrastructure.Persistence;

/// <summary>
/// Design-time factory for EF Core migrations.
/// Uses Azure SQL as per KoreNet requirements.
/// </summary>
public sealed class DesignTimeVerificationDbContextFactory : IDesignTimeDbContextFactory<VerificationDbContext>
{
    public VerificationDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<VerificationDbContext>();

        var connectionString = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING");

        optionsBuilder.UseKoreDb(connectionString, sqlserver: o =>
        {
            o.MigrationsHistoryTable("__EFMigrationsHistory", "verification_core");
        });

        return new VerificationDbContext(optionsBuilder.Options);
    }
}

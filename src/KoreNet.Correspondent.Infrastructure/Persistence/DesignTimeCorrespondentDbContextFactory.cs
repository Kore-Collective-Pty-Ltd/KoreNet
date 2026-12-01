using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.Correspondent.Infrastructure.Persistence;

/// <summary>
/// Design-time factory for EF Core migrations.
/// </summary>
public sealed class DesignTimeCorrespondentDbContextFactory : IDesignTimeDbContextFactory<CorrespondentDbContext>
{
    public CorrespondentDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<CorrespondentDbContext>();

        var connectionString = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING");

        optionsBuilder.UseKoreDb(connectionString);

        return new CorrespondentDbContext(optionsBuilder.Options);
    }
}

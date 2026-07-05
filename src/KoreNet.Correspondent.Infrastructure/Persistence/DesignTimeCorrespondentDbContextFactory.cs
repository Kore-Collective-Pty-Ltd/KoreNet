using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Correspondent.Infrastructure.Persistence;

/// <summary>
/// Design-time factory for EF Core migrations.
/// </summary>
public sealed class DesignTimeCorrespondentDbContextFactory : IDesignTimeDbContextFactory<CorrespondentDbContext>
{
    public CorrespondentDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<CorrespondentDbContext>();

        var connectionString = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? "Host=localhost;Database=korenet_correspondent;Username=postgres;SSL Mode=Prefer";

        optionsBuilder.UseNpgsql(connectionString);

        return new CorrespondentDbContext(optionsBuilder.Options);
    }
}

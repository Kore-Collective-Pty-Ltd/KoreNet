using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.AzureSql;

/// <summary>
/// Design-time factory for <c>dotnet ef</c>. Never used at runtime.
/// </summary>
/// <remarks>
/// Reads <c>KORENET_SQL_CONNECTION_STRING</c> when present so scaffolding can
/// target a live database. Migration generation itself needs only the provider,
/// so a non-resolving placeholder is sufficient and keeps credentials out of
/// the build.
/// </remarks>
public sealed class KoreNetSqlDbContextFactory : IDesignTimeDbContextFactory<KoreNetSqlDbContext>
{
    public KoreNetSqlDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? "Server=tcp:localhost,1433;Database=KoreNetProd;Encrypt=True;TrustServerCertificate=True;";

        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseSqlServer(cs, sql =>
            {
                sql.MigrationsAssembly(typeof(KoreNetSqlDbContext).Assembly.GetName().Name);
                sql.MigrationsHistoryTable(
                    KoreNetSqlDbContext.MigrationsHistoryTable,
                    KoreNetSqlDbContext.MigrationsHistorySchema);
            })
            .Options;

        return new KoreNetSqlDbContext(options);
    }
}

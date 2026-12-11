using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.GenesisFinalization.Infrastructure.Persistence;

public sealed class DesignTimeGenesisDbContextFactory : IDesignTimeDbContextFactory<GenesisDbContext>
{
    public GenesisDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Genesis_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("SQLSERVER_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set Genesis_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING for EF migrations.");
        var optionsBuilder = new DbContextOptionsBuilder<GenesisDbContext>();
        optionsBuilder.UseKoreDb(cs, sqlserver: sqlOptions =>
            sqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "genesis_core"));
        return new GenesisDbContext(optionsBuilder.Options);
    }
}

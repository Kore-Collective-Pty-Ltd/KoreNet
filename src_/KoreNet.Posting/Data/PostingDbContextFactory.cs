using System.Collections.Generic;
using KoreNet.Common.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using Microsoft.Extensions.Configuration;

namespace KoreNet.Posting.Data;

public sealed class PostingDbContextFactory : IDesignTimeDbContextFactory<PostingDbContext>
{
    public PostingDbContext CreateDbContext(string[] args)
    {
        // Must go through UseKoreDb so the PgLegacyTypeMapModelCustomizer is
        // applied at design time — otherwise the scaffolded model snapshot
        // diverges from the runtime model and MigrateAsync fails with
        // PendingModelChangesWarning in production.
        var cfg = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["KoreDb:Provider"] = "sqlserver",
                ["ConnectionStrings:FabricSqlDb"] =
                    "Server=(localdb)\\mssqllocaldb;Database=KoreNetPostingDesign;Trusted_Connection=True;TrustServerCertificate=True",
            })
            .Build();
        var options = new DbContextOptionsBuilder<PostingDbContext>()
            .UseKoreDb(null, cfg)
            .Options;
        return new PostingDbContext(options);
    }
}

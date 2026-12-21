using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreWorkflow.Fabric.Data;

/// <summary>Used only by `dotnet ef` to scaffold migrations; never connects.</summary>
internal sealed class DesignTimeFactory : IDesignTimeDbContextFactory<FabricDbContext>
{
    public FabricDbContext CreateDbContext(string[] args) =>
        new(new DbContextOptionsBuilder<FabricDbContext>()
            .UseSqlServer("Server=design-time;Database=design-time", s => s.MigrationsHistoryTable("__EFMigrationsHistory", FabricDbContext.Schema))
            .Options);
}

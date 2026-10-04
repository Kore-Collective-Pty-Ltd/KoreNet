using KoreNet.Clearing.SA.Core.Entities;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Clearing.SA.Infrastructure.Persistence;

public sealed class ClearingDbContext : DbContext
{
    public DbSet<ClearingReconciliationLog> ClearingReconciliationLogs => Set<ClearingReconciliationLog>();
    public DbSet<MismatchCase> MismatchCases => Set<MismatchCase>();

    public ClearingDbContext(DbContextOptions<ClearingDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";

        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<ClearingReconciliationLog>(e =>
        {
            e.ToTable("sa_clearing_reconciliation_log");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<MismatchCase>(e =>
        {
            e.ToTable("sa_mismatch_cases");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}

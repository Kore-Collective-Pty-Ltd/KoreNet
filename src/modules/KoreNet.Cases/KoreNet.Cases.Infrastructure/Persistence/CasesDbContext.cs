using KoreNet.Cases.Core.Entities;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Cases.Infrastructure.Persistence;

public sealed class CasesDbContext : DbContext
{
    public DbSet<Case> Cases => Set<Case>();
    public DbSet<CaseEvent> CaseEvents => Set<CaseEvent>();
    public DbSet<EvidenceExport> EvidenceExports => Set<EvidenceExport>();

    public CasesDbContext(DbContextOptions<CasesDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";

        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<Case>(e =>
        {
            e.ToTable("cases");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.CaseType).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.Severity).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.Owner).HasMaxLength(256);
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasIndex(x => new { x.TenantId, x.CaseType, x.Status });
            e.HasIndex(x => new { x.TenantId, x.Status, x.SlaDueAt });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<CaseEvent>(e =>
        {
            e.ToTable("case_events");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.PayloadJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CorrelationId).HasMaxLength(128);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.CaseId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<EvidenceExport>(e =>
        {
            e.ToTable("evidence_exports");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.StorageUri).HasMaxLength(2048);
            e.Property(x => x.Checksum).HasMaxLength(128);
            e.Property(x => x.ContentType).HasMaxLength(128);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.CaseId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}

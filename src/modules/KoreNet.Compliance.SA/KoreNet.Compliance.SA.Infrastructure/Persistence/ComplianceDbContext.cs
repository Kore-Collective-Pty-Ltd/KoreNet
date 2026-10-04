using KoreNet.Compliance.SA.Core.Entities;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Compliance.SA.Infrastructure.Persistence;

public sealed class ComplianceDbContext : DbContext
{
    public DbSet<ComplianceFlag> ComplianceFlags => Set<ComplianceFlag>();
    public DbSet<ComplianceBasis> ComplianceBases => Set<ComplianceBasis>();

    public ComplianceDbContext(DbContextOptions<ComplianceDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";

        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<ComplianceFlag>(e =>
        {
            e.ToTable("sa_compliance_flags");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.FlagType).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.Source).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.AccountHash).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasIndex(x => new { x.TenantId, x.Status });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<ComplianceBasis>(e =>
        {
            e.ToTable("sa_compliance_basis");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.LawfulBasis).HasMaxLength(512);
            e.Property(x => x.Owner).HasMaxLength(256);
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.FlagId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}

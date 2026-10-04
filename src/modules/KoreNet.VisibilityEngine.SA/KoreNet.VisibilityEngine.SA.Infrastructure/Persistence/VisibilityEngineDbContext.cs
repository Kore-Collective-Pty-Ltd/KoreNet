using KoreNet.VisibilityEngine.SA.Core.Entities;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;

public sealed class VisibilityEngineDbContext : DbContext
{
    public DbSet<VisibilityTransitionError> VisibilityTransitionErrors => Set<VisibilityTransitionError>();
    public DbSet<ApoVisibility>             ApoVisibilities            => Set<ApoVisibility>();
    public DbSet<PasaNodeDeskCrossing>      PasaNodeDeskCrossings      => Set<PasaNodeDeskCrossing>();

    public VisibilityEngineDbContext(DbContextOptions<VisibilityEngineDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";

        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<VisibilityTransitionError>(e =>
        {
            e.ToTable("sa_visibility_transition_errors");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<ApoVisibility>(e =>
        {
            e.ToTable("sa_apo_visibility");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Uetr).IsRequired().HasMaxLength(64);
            e.Property(x => x.Currency).IsRequired().HasMaxLength(3);
            e.Property(x => x.Amount).HasColumnType("numeric(23,4)");
            e.Property(x => x.LastEvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.Uetr).IsUnique();
            e.HasIndex(x => new { x.TenantId, x.State });
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<PasaNodeDeskCrossing>(e =>
        {
            e.ToTable("sa_pasa_node_desk_crossings");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Uetr).IsRequired().HasMaxLength(64);
            e.Property(x => x.NodeDeskId).IsRequired().HasMaxLength(128);
            e.Property(x => x.RawResponseJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.Uetr);
            e.HasIndex(x => new { x.TenantId, x.Uetr, x.CheckedAt });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}

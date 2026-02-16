using KoreNet.VisibilityEngine.SA.Core.Entities;
using KoreNet.Persistence.Postgres.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;

public sealed class VisibilityEngineDbContext : DbContext
{
    public DbSet<VisibilityTransitionError> VisibilityTransitionErrors => Set<VisibilityTransitionError>();

    public VisibilityEngineDbContext(DbContextOptions<VisibilityEngineDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<VisibilityTransitionError>(e =>
        {
            e.ToTable("sa_visibility_transition_errors");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.EvidenceJson).HasColumnType("jsonb");
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}

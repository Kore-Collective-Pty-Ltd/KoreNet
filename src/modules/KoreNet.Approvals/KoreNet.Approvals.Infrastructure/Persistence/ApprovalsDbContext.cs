using KoreNet.Approvals.Core.Entities;
using KoreNet.Persistence.Postgres.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Approvals.Infrastructure.Persistence;

public sealed class ApprovalsDbContext : DbContext
{
    public DbSet<Approval> Approvals => Set<Approval>();
    public DbSet<ApprovalStep> ApprovalSteps => Set<ApprovalStep>();
    public DbSet<ApprovalAudit> ApprovalAudits => Set<ApprovalAudit>();

    public ApprovalsDbContext(DbContextOptions<ApprovalsDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<Approval>(e =>
        {
            e.ToTable("approvals");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.PolicyKey).HasMaxLength(256);
            e.Property(x => x.RequestedBy).HasMaxLength(256);
            e.Property(x => x.ApprovedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.SubjectType, x.SubjectId });
            e.HasIndex(x => new { x.TenantId, x.Status });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<ApprovalStep>(e =>
        {
            e.ToTable("approval_steps");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Actor).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.ApprovalId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<ApprovalAudit>(e =>
        {
            e.ToTable("approvals_audit");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Action).HasMaxLength(256);
            e.Property(x => x.CorrelationId).HasMaxLength(128);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.ApprovalId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}

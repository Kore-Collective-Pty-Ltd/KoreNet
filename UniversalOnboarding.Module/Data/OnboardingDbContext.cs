using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Data;

/// <summary>
/// Universal Onboarding Factory persistence context.
/// Provider: Microsoft SQL Server / Azure SQL ONLY (registered in Program.cs
/// via UseSqlServer; no PostgreSQL driver is referenced by this assembly).
/// Schemas: registry, policy, onboarding, dsm, audit.
/// </summary>
public class OnboardingDbContext : DbContext
{
    public OnboardingDbContext(DbContextOptions<OnboardingDbContext> options) : base(options) { }

    // registry schema
    public DbSet<TemplateEntity> Templates => Set<TemplateEntity>();
    public DbSet<CapabilityEntity> Capabilities => Set<CapabilityEntity>();
    public DbSet<ModuleCatalogEntity> ModuleCatalog => Set<ModuleCatalogEntity>();
    public DbSet<JurisdictionPackEntity> JurisdictionPacks => Set<JurisdictionPackEntity>();

    // policy schema
    public DbSet<PolicyEntity> Policies => Set<PolicyEntity>();

    // onboarding schema
    public DbSet<OnboardingApplicationEntity> Applications => Set<OnboardingApplicationEntity>();
    public DbSet<OnboardingStateEventEntity> StateEvents => Set<OnboardingStateEventEntity>();
    public DbSet<OnboardingApprovalEntity> Approvals => Set<OnboardingApprovalEntity>();

    // dsm schema
    public DbSet<DesiredStateManifestEntity> DesiredStateManifests => Set<DesiredStateManifestEntity>();
    public DbSet<DsmApprovalEntity> DsmApprovals => Set<DsmApprovalEntity>();
    public DbSet<ProvisioningPlanEntity> ProvisioningPlans => Set<ProvisioningPlanEntity>();
    public DbSet<ObservedStateManifestEntity> ObservedStateManifests => Set<ObservedStateManifestEntity>();
    public DbSet<DriftReportEntity> DriftReports => Set<DriftReportEntity>();

    // audit schema
    public DbSet<AuditEventEntity> AuditEvents => Set<AuditEventEntity>();

    // Lifecycle extensions — §40/§44/§51/§58/§63
    public DbSet<LifecycleEventEntity> LifecycleEvents => Set<LifecycleEventEntity>();
    public DbSet<ChangeRequestEntity> ChangeRequests => Set<ChangeRequestEntity>();
    public DbSet<DecommissioningCaseEntity> DecommissioningCases => Set<DecommissioningCaseEntity>();
    public DbSet<BulkBatchEntity> BulkBatches => Set<BulkBatchEntity>();
    public DbSet<EvidencePackEntity> EvidencePacks => Set<EvidencePackEntity>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<TemplateEntity>(e =>
        {
            e.HasIndex(t => t.TemplateKey).IsUnique();
            e.HasIndex(t => new { t.Category, t.Status });
            e.Property(t => t.CreatedAt).HasColumnType("datetime2");
            e.Property(t => t.UpdatedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<CapabilityEntity>(e =>
        {
            e.HasIndex(c => c.CapabilityKey).IsUnique();
            e.Property(c => c.CreatedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<ModuleCatalogEntity>(e =>
        {
            e.HasIndex(m => m.ModuleKey).IsUnique();
            e.HasIndex(m => m.ProductionStatus);
            e.Property(m => m.CreatedAt).HasColumnType("datetime2");
            e.Property(m => m.UpdatedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<JurisdictionPackEntity>(e =>
        {
            e.HasIndex(j => j.JurisdictionKey).IsUnique();
            e.Property(j => j.CreatedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<PolicyEntity>(e =>
        {
            e.HasIndex(p => new { p.PolicyKey, p.Version }).IsUnique();
            e.HasIndex(p => new { p.Phase, p.Enabled });
            e.Property(p => p.CreatedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<OnboardingApplicationEntity>(e =>
        {
            e.HasIndex(a => a.OnboardingId).IsUnique();
            e.HasIndex(a => a.IdempotencyKey).IsUnique().HasFilter("[idempotency_key] IS NOT NULL");
            e.HasIndex(a => a.CorrelationId);
            e.HasIndex(a => new { a.Kind, a.State });
            e.HasIndex(a => a.CandidateTenantId);
            e.Property(a => a.CreatedAt).HasColumnType("datetime2");
            e.Property(a => a.UpdatedAt).HasColumnType("datetime2");
            e.Property(a => a.SubmittedAt).HasColumnType("datetime2");
            e.Property(a => a.ActivatedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<OnboardingStateEventEntity>(e =>
        {
            e.HasIndex(s => s.OnboardingId);
            e.HasIndex(s => s.CorrelationId);
            e.Property(s => s.TransitionedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<OnboardingApprovalEntity>(e =>
        {
            e.HasIndex(a => new { a.OnboardingId, a.Subject, a.Stage });
            e.Property(a => a.CreatedAt).HasColumnType("datetime2");
            e.Property(a => a.DecidedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<DesiredStateManifestEntity>(e =>
        {
            e.HasIndex(d => d.ManifestId).IsUnique();
            e.HasIndex(d => new { d.OnboardingId, d.Sequence }).IsUnique();
            e.HasIndex(d => new { d.TenantId, d.State });
            e.Property(d => d.CreatedAt).HasColumnType("datetime2");
            e.Property(d => d.ApprovedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<DsmApprovalEntity>(e =>
        {
            e.HasIndex(a => new { a.DsmId, a.Stage });
            e.Property(a => a.CreatedAt).HasColumnType("datetime2");
            e.Property(a => a.DecidedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<ProvisioningPlanEntity>(e =>
        {
            e.HasIndex(p => p.DsmId);
            e.HasIndex(p => new { p.OnboardingId, p.State });
            e.Property(p => p.CreatedAt).HasColumnType("datetime2");
            e.Property(p => p.AppliedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<ObservedStateManifestEntity>(e =>
        {
            e.HasIndex(o => new { o.OnboardingId, o.ObservedAt });
            e.HasIndex(o => o.TenantId);
            e.Property(o => o.ObservedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<DriftReportEntity>(e =>
        {
            e.HasIndex(d => new { d.OnboardingId, d.CreatedAt });
            e.HasIndex(d => d.State);
            e.Property(d => d.CreatedAt).HasColumnType("datetime2");
            e.Property(d => d.ResolvedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<AuditEventEntity>(e =>
        {
            e.HasIndex(a => new { a.OnboardingId, a.OccurredAt });
            e.HasIndex(a => a.CorrelationId);
            e.HasIndex(a => a.Action);
            e.Property(a => a.OccurredAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<LifecycleEventEntity>(e =>
        {
            e.HasIndex(x => new { x.PublishStatus, x.OccurredAt });
            e.HasIndex(x => new { x.OnboardingId, x.OccurredAt });
            e.Property(x => x.OccurredAt).HasColumnType("datetime2");
            e.Property(x => x.PublishedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<ChangeRequestEntity>(e =>
        {
            e.HasIndex(x => new { x.OnboardingId, x.State });
            e.HasIndex(x => x.Ticket);
            e.Property(x => x.CreatedAt).HasColumnType("datetime2");
            e.Property(x => x.UpdatedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<DecommissioningCaseEntity>(e =>
        {
            e.HasIndex(x => new { x.OnboardingId, x.State });
            e.Property(x => x.CreatedAt).HasColumnType("datetime2");
            e.Property(x => x.UpdatedAt).HasColumnType("datetime2");
            e.Property(x => x.DecidedAt).HasColumnType("datetime2");
            e.Property(x => x.CompletedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<BulkBatchEntity>(e =>
        {
            e.HasIndex(x => new { x.Kind, x.CreatedAt });
            e.Property(x => x.CreatedAt).HasColumnType("datetime2");
            e.Property(x => x.CompletedAt).HasColumnType("datetime2");
        });

        modelBuilder.Entity<EvidencePackEntity>(e =>
        {
            e.HasIndex(x => new { x.OnboardingId, x.Version });
            e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        });

        // Feature agents register their entities via IEntityTypeConfiguration<T>
        // classes — picked up automatically; do not edit this file.
        modelBuilder.ApplyConfigurationsFromAssembly(typeof(OnboardingDbContext).Assembly);
    }
}

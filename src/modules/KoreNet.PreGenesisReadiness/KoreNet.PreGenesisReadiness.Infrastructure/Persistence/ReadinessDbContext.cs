using KoreNet.Persistence.SqlServer.Conventions;
using KoreNet.PreGenesisReadiness.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Persistence;

public sealed class ReadinessDbContext : DbContext
{
    // readiness_core schema
    public DbSet<ReadinessRun> ReadinessRuns => Set<ReadinessRun>();
    public DbSet<ReadinessCheckResult> ReadinessCheckResults => Set<ReadinessCheckResult>();
    public DbSet<DomainReadinessResult> DomainReadinessResults => Set<DomainReadinessResult>();

    // readiness_audit schema
    public DbSet<ReadinessAuditEntry> ReadinessAuditEntries => Set<ReadinessAuditEntry>();

    // readiness_exceptions schema
    public DbSet<RemediationRecord> RemediationRecords => Set<RemediationRecord>();
    public DbSet<ReadinessException> ReadinessExceptions => Set<ReadinessException>();

    // readiness_reports schema
    public DbSet<ReadinessReport> ReadinessReports => Set<ReadinessReport>();

    public ReadinessDbContext(DbContextOptions<ReadinessDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";
        var textColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "text";

        base.OnModelCreating(modelBuilder);

        // ========== readiness_core schema ==========

        modelBuilder.Entity<ReadinessRun>(e =>
        {
            e.ToTable("readiness_runs", "readiness_core");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunLabel).HasMaxLength(256).IsRequired();
            e.Property(x => x.OverallClassification).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.ReadinessScore).HasColumnType("numeric(8,4)");
            e.Property(x => x.SummaryJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.StartedAt);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<ReadinessCheckResult>(e =>
        {
            e.ToTable("readiness_check_results", "readiness_core");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.Domain).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.CheckName).HasMaxLength(256).IsRequired();
            e.Property(x => x.EntityReference).HasMaxLength(512);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(32);
            e.Property(x => x.StatusDetail).HasMaxLength(2048);
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.Domain });
            e.HasIndex(x => new { x.RunId, x.IsGenesisBlocker });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<DomainReadinessResult>(e =>
        {
            e.ToTable("domain_readiness_results", "readiness_core");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.Domain).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Classification).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.DomainScore).HasColumnType("numeric(8,4)");
            e.Property(x => x.DetailJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.Domain }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== readiness_audit schema ==========

        modelBuilder.Entity<ReadinessAuditEntry>(e =>
        {
            e.ToTable("readiness_audit_entries", "readiness_audit");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.Domain).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.CheckName).HasMaxLength(256).IsRequired();
            e.Property(x => x.EntityReference).HasMaxLength(512);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(32);
            e.Property(x => x.StatusDetail).HasMaxLength(2048);
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ExecutedBy).HasMaxLength(256);
            e.Property(x => x.CorrelationId).HasMaxLength(128);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => x.CorrelationId);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== readiness_exceptions schema ==========

        modelBuilder.Entity<RemediationRecord>(e =>
        {
            e.ToTable("remediation_records", "readiness_exceptions");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.Domain).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.EntityReference).HasMaxLength(512);
            e.Property(x => x.IssueType).HasMaxLength(128);
            e.Property(x => x.Severity).HasConversion<string>().HasMaxLength(32);
            e.Property(x => x.RecommendedAction).HasMaxLength(4096);
            e.Property(x => x.OwnerModule).HasMaxLength(256);
            e.Property(x => x.DependentComponentsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.DependencyChainJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ResolvedBy).HasMaxLength(256);
            e.Property(x => x.ResolutionNotes).HasMaxLength(4096);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.BlockerFlag });
            e.HasIndex(x => x.IsResolved);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<ReadinessException>(e =>
        {
            e.ToTable("readiness_exceptions", "readiness_exceptions");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.Domain).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.ExceptionType).HasMaxLength(256);
            e.Property(x => x.Message).HasMaxLength(4096);
            e.Property(x => x.AttributedTo).HasMaxLength(512);
            e.Property(x => x.AttributedModule).HasMaxLength(256);
            e.Property(x => x.AttributedWorkflow).HasMaxLength(256);
            e.Property(x => x.AttributedIntegration).HasMaxLength(256);
            e.Property(x => x.StackTrace).HasColumnType(textColumnType);
            e.Property(x => x.ContextJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.IsBlocker });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== readiness_reports schema ==========

        modelBuilder.Entity<ReadinessReport>(e =>
        {
            e.ToTable("readiness_reports", "readiness_reports");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.ReportType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Title).HasMaxLength(512);
            e.Property(x => x.OverallClassification).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.ContentJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ContentCsv).HasColumnType(textColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.ReportType }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}

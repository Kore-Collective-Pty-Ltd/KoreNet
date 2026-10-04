using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PostGenesisVerification.Infrastructure.Persistence;

/// <summary>
/// EF Core DbContext for Post-Genesis Verification persistence.
/// Uses 4 schemas: verification_core, verification_audit, verification_checks, verification_reports.
/// </summary>
public sealed class VerificationDbContext : DbContext
{
    public VerificationDbContext(DbContextOptions<VerificationDbContext> options) : base(options) { }

    // verification_core
    public DbSet<VerificationRun> VerificationRuns => Set<VerificationRun>();
    public DbSet<VerificationSectionResult> VerificationSectionResults => Set<VerificationSectionResult>();

    // verification_checks
    public DbSet<VerificationCheckEntry> VerificationCheckEntries => Set<VerificationCheckEntry>();

    // verification_audit
    public DbSet<VerificationAuditEntry> VerificationAuditEntries => Set<VerificationAuditEntry>();

    // verification_reports
    public DbSet<VerificationReport> VerificationReports => Set<VerificationReport>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";
        var textColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "text";

        base.OnModelCreating(modelBuilder);

        // === verification_core schema ===
        modelBuilder.Entity<VerificationRun>(entity =>
        {
            entity.ToTable("verification_runs", "verification_core");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).HasColumnName("id");
            entity.Property(e => e.TenantId).HasColumnName("tenant_id");
            entity.Property(e => e.RunLabel).HasColumnName("run_label").HasMaxLength(500);
            entity.Property(e => e.Status).HasColumnName("status").HasConversion<string>().HasMaxLength(50);
            entity.Property(e => e.TotalSections).HasColumnName("total_sections");
            entity.Property(e => e.PassedSections).HasColumnName("passed_sections");
            entity.Property(e => e.FailedSections).HasColumnName("failed_sections");
            entity.Property(e => e.WarningSections).HasColumnName("warning_sections");
            entity.Property(e => e.StartedAt).HasColumnName("started_at");
            entity.Property(e => e.CompletedAt).HasColumnName("completed_at");
            entity.Property(e => e.FinalState).HasColumnName("final_state").HasConversion<string>().HasMaxLength(50);
            entity.Property(e => e.SummaryJson).HasColumnName("summary_json").HasColumnType(jsonColumnType);
            entity.Property(e => e.CreatedAt).HasColumnName("created_at");
            entity.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(200);
            entity.Property(e => e.UpdatedAt).HasColumnName("updated_at");
            entity.Property(e => e.UpdatedBy).HasColumnName("updated_by").HasMaxLength(200);

            entity.HasIndex(e => e.TenantId).HasDatabaseName("ix_verification_runs_tenant_id");
            entity.HasIndex(e => e.StartedAt).HasDatabaseName("ix_verification_runs_started_at");
            entity.HasIndex(e => e.Status).HasDatabaseName("ix_verification_runs_status");

            entity.Ignore(e => e.DomainEvents);
        });

        modelBuilder.Entity<VerificationSectionResult>(entity =>
        {
            entity.ToTable("verification_section_results", "verification_core");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).HasColumnName("id");
            entity.Property(e => e.TenantId).HasColumnName("tenant_id");
            entity.Property(e => e.RunId).HasColumnName("run_id");
            entity.Property(e => e.Section).HasColumnName("section").HasConversion<string>().HasMaxLength(100);
            entity.Property(e => e.Status).HasColumnName("status").HasConversion<string>().HasMaxLength(50);
            entity.Property(e => e.ChecksPassed).HasColumnName("checks_passed");
            entity.Property(e => e.ChecksFailed).HasColumnName("checks_failed");
            entity.Property(e => e.ChecksWarning).HasColumnName("checks_warning");
            entity.Property(e => e.TotalChecks).HasColumnName("total_checks");
            entity.Property(e => e.StartedAt).HasColumnName("started_at");
            entity.Property(e => e.CompletedAt).HasColumnName("completed_at");
            entity.Property(e => e.DetailJson).HasColumnName("detail_json").HasColumnType(jsonColumnType);
            entity.Property(e => e.FindingsJson).HasColumnName("findings_json").HasColumnType(jsonColumnType);
            entity.Property(e => e.CreatedAt).HasColumnName("created_at");
            entity.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(200);
            entity.Property(e => e.UpdatedAt).HasColumnName("updated_at");
            entity.Property(e => e.UpdatedBy).HasColumnName("updated_by").HasMaxLength(200);

            entity.HasIndex(e => e.RunId).HasDatabaseName("ix_verification_section_results_run_id");
            entity.HasIndex(e => new { e.RunId, e.Section }).IsUnique().HasDatabaseName("ix_verification_section_results_run_section");

            entity.Ignore(e => e.DomainEvents);
        });

        // === verification_checks schema ===
        modelBuilder.Entity<VerificationCheckEntry>(entity =>
        {
            entity.ToTable("verification_check_entries", "verification_checks");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).HasColumnName("id");
            entity.Property(e => e.TenantId).HasColumnName("tenant_id");
            entity.Property(e => e.RunId).HasColumnName("run_id");
            entity.Property(e => e.Section).HasColumnName("section").HasConversion<string>().HasMaxLength(100);
            entity.Property(e => e.CheckName).HasColumnName("check_name").HasMaxLength(200);
            entity.Property(e => e.CheckDescription).HasColumnName("check_description").HasMaxLength(1000);
            entity.Property(e => e.Result).HasColumnName("result").HasConversion<string>().HasMaxLength(50);
            entity.Property(e => e.Severity).HasColumnName("severity").HasConversion<string>().HasMaxLength(50);
            entity.Property(e => e.ExpectedValue).HasColumnName("expected_value").HasMaxLength(1000);
            entity.Property(e => e.ActualValue).HasColumnName("actual_value").HasMaxLength(1000);
            entity.Property(e => e.FindingMessage).HasColumnName("finding_message").HasMaxLength(2000);
            entity.Property(e => e.DetailJson).HasColumnName("detail_json").HasColumnType(jsonColumnType);
            entity.Property(e => e.CreatedAt).HasColumnName("created_at");
            entity.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(200);
            entity.Property(e => e.UpdatedAt).HasColumnName("updated_at");
            entity.Property(e => e.UpdatedBy).HasColumnName("updated_by").HasMaxLength(200);

            entity.HasIndex(e => e.RunId).HasDatabaseName("ix_verification_check_entries_run_id");
            entity.HasIndex(e => new { e.RunId, e.Section }).HasDatabaseName("ix_verification_check_entries_run_section");
            entity.HasIndex(e => e.Result).HasDatabaseName("ix_verification_check_entries_result");

            entity.Ignore(e => e.DomainEvents);
        });

        // === verification_audit schema ===
        modelBuilder.Entity<VerificationAuditEntry>(entity =>
        {
            entity.ToTable("verification_audit_entries", "verification_audit");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).HasColumnName("id");
            entity.Property(e => e.TenantId).HasColumnName("tenant_id");
            entity.Property(e => e.RunId).HasColumnName("run_id");
            entity.Property(e => e.Section).HasColumnName("section").HasConversion<string>().HasMaxLength(100);
            entity.Property(e => e.Action).HasColumnName("action").HasMaxLength(200);
            entity.Property(e => e.EntityType).HasColumnName("entity_type").HasMaxLength(200);
            entity.Property(e => e.EntityId).HasColumnName("entity_id");
            entity.Property(e => e.EntityReference).HasColumnName("entity_reference").HasMaxLength(500);
            entity.Property(e => e.IsSuccessful).HasColumnName("is_successful");
            entity.Property(e => e.DetailJson).HasColumnName("detail_json").HasColumnType(jsonColumnType);
            entity.Property(e => e.CorrelationId).HasColumnName("correlation_id").HasMaxLength(200);
            entity.Property(e => e.CreatedAt).HasColumnName("created_at");
            entity.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(200);
            entity.Property(e => e.UpdatedAt).HasColumnName("updated_at");
            entity.Property(e => e.UpdatedBy).HasColumnName("updated_by").HasMaxLength(200);

            entity.HasIndex(e => e.RunId).HasDatabaseName("ix_verification_audit_entries_run_id");
            entity.HasIndex(e => e.CorrelationId).HasDatabaseName("ix_verification_audit_entries_correlation_id");

            entity.Ignore(e => e.DomainEvents);
        });

        // === verification_reports schema ===
        modelBuilder.Entity<VerificationReport>(entity =>
        {
            entity.ToTable("verification_reports", "verification_reports");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).HasColumnName("id");
            entity.Property(e => e.TenantId).HasColumnName("tenant_id");
            entity.Property(e => e.RunId).HasColumnName("run_id");
            entity.Property(e => e.ReportType).HasColumnName("report_type").HasMaxLength(200);
            entity.Property(e => e.Title).HasColumnName("title").HasMaxLength(500);
            entity.Property(e => e.VerificationState).HasColumnName("verification_state").HasConversion<string>().HasMaxLength(50);
            entity.Property(e => e.GeneratedAt).HasColumnName("generated_at");
            entity.Property(e => e.ContentJson).HasColumnName("content_json").HasColumnType(jsonColumnType);
            entity.Property(e => e.ContentCsv).HasColumnName("content_csv").HasColumnType(textColumnType);
            entity.Property(e => e.CreatedAt).HasColumnName("created_at");
            entity.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(200);
            entity.Property(e => e.UpdatedAt).HasColumnName("updated_at");
            entity.Property(e => e.UpdatedBy).HasColumnName("updated_by").HasMaxLength(200);

            entity.HasIndex(e => e.RunId).HasDatabaseName("ix_verification_reports_run_id");
            entity.HasIndex(e => new { e.RunId, e.ReportType }).IsUnique().HasDatabaseName("ix_verification_reports_run_type");

            entity.Ignore(e => e.DomainEvents);
        });
    }
}

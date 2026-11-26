using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Teams.Services;

public sealed class TeamsApprovalDbContext(DbContextOptions<TeamsApprovalDbContext> options) : DbContext(options)
{
    public DbSet<TeamsApprovalEntity> Approvals => Set<TeamsApprovalEntity>();
    public DbSet<TeamsApprovalDecisionEntity> Decisions => Set<TeamsApprovalDecisionEntity>();
    public DbSet<TeamsAuditLogEntity> Audit => Set<TeamsAuditLogEntity>();
    public DbSet<TeamsCaseEntity> Cases => Set<TeamsCaseEntity>();
    public DbSet<TeamsApprovalOutboxEntry> Outbox => Set<TeamsApprovalOutboxEntry>();
    public DbSet<TeamsM365ApprovalRequestEntity> M365Requests => Set<TeamsM365ApprovalRequestEntity>();
    public DbSet<TeamsM365ApprovalStageEntity> M365Stages => Set<TeamsM365ApprovalStageEntity>();
    public DbSet<TeamsM365ApprovalDecisionEntity> M365Decisions => Set<TeamsM365ApprovalDecisionEntity>();
    public DbSet<TeamsM365ApprovalAuditEntity> M365Audit => Set<TeamsM365ApprovalAuditEntity>();

    public override Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
    {
        foreach (var audit in ChangeTracker.Entries<TeamsAuditLogEntity>()
            .Where(entry => entry.State == EntityState.Added).Select(entry => entry.Entity).ToArray())
        {
            if (!Outbox.Local.Any(entry => entry.Id == audit.Id))
                Outbox.Add(new TeamsApprovalOutboxEntry { Id = audit.Id, CorrelationId = audit.CorrelationId,
                    EventType = audit.Action, IsError = !audit.Success, CreatedAt = audit.Timestamp, NextAttemptAt = audit.Timestamp });
        }
        return base.SaveChangesAsync(cancellationToken);
    }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";
        var approvals = modelBuilder.Entity<TeamsApprovalEntity>();
        approvals.HasOne(approval => approval.Case).WithMany().HasForeignKey(approval => approval.CaseId);
        approvals.Ignore(approval => approval.RowVersion);
        approvals.Property(approval => approval.ContextJson).HasColumnType(jsonType);
        var audit = modelBuilder.Entity<TeamsAuditLogEntity>();
        audit.HasOne(entry => entry.Case).WithMany().HasForeignKey(entry => entry.CaseId);
        audit.Property(entry => entry.PayloadJson).HasColumnType(jsonType);
        audit.Property(entry => entry.ResponseJson).HasColumnType(jsonType);
        modelBuilder.Entity<TeamsCaseEntity>().Ignore(entry => entry.RowVersion);
        modelBuilder.Entity<TeamsCaseEntity>().Property(entry => entry.MetadataJson).HasColumnType(jsonType);
        var decisions = modelBuilder.Entity<TeamsApprovalDecisionEntity>();
        decisions.Ignore(decision => decision.RowVersion);
        decisions.HasOne(decision => decision.Approval).WithMany()
            .HasForeignKey(decision => decision.ApprovalId);
        decisions.HasIndex(decision => new { decision.ApprovalId, decision.ActorAadId }).IsUnique();
        decisions.HasIndex(decision => new { decision.ApprovalId, decision.ActorGroup }).IsUnique();
        var outbox = modelBuilder.Entity<TeamsApprovalOutboxEntry>();
        outbox.ToTable("teams_approval_outbox", "teams");
        outbox.HasKey(entry => entry.Id);
        outbox.HasOne<TeamsAuditLogEntity>().WithOne().HasForeignKey<TeamsApprovalOutboxEntry>(entry => entry.Id)
            .OnDelete(DeleteBehavior.Restrict);
        outbox.Property(entry => entry.Id).HasColumnName("id");
        outbox.Property(entry => entry.CorrelationId).HasColumnName("correlation_id");
        outbox.Property(entry => entry.EventType).HasColumnName("event_type").HasMaxLength(128);
        outbox.Property(entry => entry.IsError).HasColumnName("is_error");
        outbox.Property(entry => entry.CreatedAt).HasColumnName("created_at");
        outbox.Property(entry => entry.NextAttemptAt).HasColumnName("next_attempt_at");
        outbox.Property(entry => entry.BusDelivered).HasColumnName("bus_delivered");
        outbox.Property(entry => entry.TeamsDelivered).HasColumnName("teams_delivered");
        outbox.Property(entry => entry.Attempts).HasColumnName("attempts");
        outbox.Property(entry => entry.LastError).HasColumnName("last_error").HasMaxLength(256);

        var m365Requests = modelBuilder.Entity<TeamsM365ApprovalRequestEntity>();
        m365Requests.HasIndex(request => request.Reference).IsUnique();
        m365Requests.HasIndex(request => request.DedupKey).IsUnique();
        m365Requests.Ignore(request => request.RowVersion);
        m365Requests.Property(request => request.SpecJson).HasColumnType(jsonType);
        var m365Stages = modelBuilder.Entity<TeamsM365ApprovalStageEntity>();
        m365Stages.Property(stage => stage.ApproversJson).HasColumnType(jsonType);
        m365Stages.Property(stage => stage.ConditionJson).HasColumnType(jsonType);
        m365Stages.HasOne(stage => stage.Request).WithMany()
            .HasForeignKey(stage => stage.RequestId);
        var m365Decisions = modelBuilder.Entity<TeamsM365ApprovalDecisionEntity>();
        m365Decisions.HasOne(decision => decision.Stage).WithMany()
            .HasForeignKey(decision => decision.StageId);
        var m365Audit = modelBuilder.Entity<TeamsM365ApprovalAuditEntity>();
        m365Audit.Property(entry => entry.PayloadJson).HasColumnType(jsonType);
        m365Audit.HasOne(entry => entry.Request).WithMany()
            .HasForeignKey(entry => entry.RequestId);

        // Existing SQL Server migrations store timestamps as datetimeoffset.
        // Keep UTC DateTime domain contracts while preserving the stored instant.
        if (Database.IsSqlServer())
        {
            var utc = new Microsoft.EntityFrameworkCore.Storage.ValueConversion.ValueConverter<DateTime, DateTimeOffset>(
                value => new DateTimeOffset(DateTime.SpecifyKind(value, DateTimeKind.Utc)),
                value => value.UtcDateTime);
            foreach (var property in modelBuilder.Model.GetEntityTypes().SelectMany(entity => entity.GetProperties()))
            {
                if (property.ClrType == typeof(DateTime) || property.ClrType == typeof(DateTime?))
                {
                    property.SetValueConverter(utc);
                    property.SetColumnType("datetimeoffset");
                }
            }
        }
    }
}

public sealed class TeamsApprovalOutboxEntry
{
    public Guid Id { get; set; }
    public Guid CorrelationId { get; set; }
    public string EventType { get; set; } = "";
    public bool IsError { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset NextAttemptAt { get; set; }
    public bool BusDelivered { get; set; }
    public bool TeamsDelivered { get; set; }
    public int Attempts { get; set; }
    public string? LastError { get; set; }
}

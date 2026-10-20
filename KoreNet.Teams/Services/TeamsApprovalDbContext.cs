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
        var approvals = modelBuilder.Entity<TeamsApprovalEntity>();
        approvals.HasOne(approval => approval.Case).WithMany().HasForeignKey(approval => approval.CaseId);
        approvals.Ignore(approval => approval.RowVersion);
        approvals.Property(approval => approval.ContextJson).HasColumnType("nvarchar(max)");
        var audit = modelBuilder.Entity<TeamsAuditLogEntity>();
        audit.HasOne(entry => entry.Case).WithMany().HasForeignKey(entry => entry.CaseId);
        audit.Property(entry => entry.PayloadJson).HasColumnType("nvarchar(max)");
        audit.Property(entry => entry.ResponseJson).HasColumnType("nvarchar(max)");
        modelBuilder.Entity<TeamsCaseEntity>().Ignore(entry => entry.RowVersion);
        modelBuilder.Entity<TeamsCaseEntity>().Property(entry => entry.MetadataJson).HasColumnType("nvarchar(max)");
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
    }
}

public sealed class TeamsApprovalOutboxEntry
{
    public Guid Id { get; set; }
    public Guid CorrelationId { get; set; }
    public string EventType { get; set; } = "";
    public bool IsError { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime NextAttemptAt { get; set; }
    public bool BusDelivered { get; set; }
    public bool TeamsDelivered { get; set; }
    public int Attempts { get; set; }
    public string? LastError { get; set; }
}
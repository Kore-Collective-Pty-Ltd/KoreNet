using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// Teams approval-durability schema — migrated from KoreNet.Teams'
/// TeamsApprovalDbContext.OnModelCreating into the shared Fabric store.
/// The five core Teams entities (case / approval / decision / audit / escalation
/// pack) are already mapped inline in FabricDbContext; this file covers the
/// outbox, the card-nonce store, the M365 universal-approval tables and the
/// unique constraints that used to be fluent-only.
/// </summary>
public class TeamsApprovalOutboxEntryConfiguration : IEntityTypeConfiguration<TeamsApprovalOutboxEntry>
{
    public void Configure(EntityTypeBuilder<TeamsApprovalOutboxEntry> outbox)
    {
        outbox.ToTable("teams_approval_outbox", "teams");
        outbox.HasKey(entry => entry.Id);
        outbox.HasOne<TeamsAuditLogEntity>().WithOne()
            .HasForeignKey<TeamsApprovalOutboxEntry>(entry => entry.Id)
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
        outbox.HasIndex(entry => entry.NextAttemptAt)
            .HasDatabaseName("IX_teams_approval_outbox_pending")
            .HasFilter("[bus_delivered] = 0 OR [teams_delivered] = 0");
    }
}

public class TeamsCardNonceEntityConfiguration : IEntityTypeConfiguration<TeamsCardNonceEntity>
{
    public void Configure(EntityTypeBuilder<TeamsCardNonceEntity> nonce)
    {
        nonce.ToTable("teams_card_nonce", "teams");
        nonce.HasKey(entry => entry.NonceSha256);
        nonce.Property(entry => entry.NonceSha256).HasColumnName("nonce_sha256").HasMaxLength(64);
        nonce.Property(entry => entry.ExpiresAt).HasColumnName("expires_at");
        nonce.HasIndex(entry => entry.ExpiresAt).HasDatabaseName("IX_teams_card_nonce_expiry");
    }
}

public class TeamsApprovalDecisionDurabilityConfiguration : IEntityTypeConfiguration<TeamsApprovalDecisionEntity>
{
    public void Configure(EntityTypeBuilder<TeamsApprovalDecisionEntity> decisions)
    {
        // Idempotent-decision guards that used to live in TeamsApprovalDbContext.
        decisions.HasIndex(decision => new { decision.ApprovalId, decision.ActorAadId }).IsUnique();
        decisions.HasIndex(decision => new { decision.ApprovalId, decision.ActorGroup }).IsUnique();
    }
}

public class TeamsM365ApprovalRequestConfiguration : IEntityTypeConfiguration<TeamsM365ApprovalRequestEntity>
{
    public void Configure(EntityTypeBuilder<TeamsM365ApprovalRequestEntity> requests)
    {
        requests.HasIndex(request => request.Reference).IsUnique();
        requests.HasIndex(request => request.DedupKey).IsUnique();
    }
}

public class TeamsM365ApprovalStageConfiguration : IEntityTypeConfiguration<TeamsM365ApprovalStageEntity>
{
    public void Configure(EntityTypeBuilder<TeamsM365ApprovalStageEntity> stages)
    {
        stages.HasOne(stage => stage.Request).WithMany()
            .HasForeignKey(stage => stage.RequestId);
    }
}

public class TeamsM365ApprovalDecisionConfiguration : IEntityTypeConfiguration<TeamsM365ApprovalDecisionEntity>
{
    public void Configure(EntityTypeBuilder<TeamsM365ApprovalDecisionEntity> decisions)
    {
        decisions.HasOne(decision => decision.Stage).WithMany()
            .HasForeignKey(decision => decision.StageId);
    }
}

public class TeamsM365ApprovalAuditConfiguration : IEntityTypeConfiguration<TeamsM365ApprovalAuditEntity>
{
    public void Configure(EntityTypeBuilder<TeamsM365ApprovalAuditEntity> audit)
    {
        audit.HasOne(entry => entry.Request).WithMany()
            .HasForeignKey(entry => entry.RequestId);
    }
}

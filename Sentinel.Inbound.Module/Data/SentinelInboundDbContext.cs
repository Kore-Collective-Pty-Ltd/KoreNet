using Microsoft.EntityFrameworkCore;
using Sentinel.Inbound.Module.Data.Entities;

namespace Sentinel.Inbound.Module.Data;

/// <summary>
/// Entity Framework Core DbContext for Sentinel Inbound Non-Posted module.
/// Database: koresql0001.database.windows.net
/// </summary>
public class SentinelInboundDbContext : DbContext
{
    public SentinelInboundDbContext(DbContextOptions<SentinelInboundDbContext> options) : base(options) { }

    public DbSet<SentinelInboundIncidentEntity> Incidents { get; set; } = null!;
    public DbSet<SentinelInboundTransitionEntity> Transitions { get; set; } = null!;
    public DbSet<SentinelInboundEvidenceEntity> Evidence { get; set; } = null!;
    public DbSet<SentinelInboundNarrativeEntity> Narratives { get; set; } = null!;
    public DbSet<SentinelNarrativeChangeEntity> NarrativeChanges { get; set; } = null!;
    public DbSet<SentinelInboundEscalationEntity> Escalations { get; set; } = null!;
    public DbSet<SentinelBankLedgerInferenceEntity> LedgerInferences { get; set; } = null!;
    public DbSet<SentinelRegulatorBriefingEntity> RegulatorBriefings { get; set; } = null!;
    public DbSet<SentinelSubmissionEntity> Submissions { get; set; } = null!;
    public DbSet<SentinelInboundSignalEntity> Signals { get; set; } = null!;
    public DbSet<SentinelShadowModeStateEntity> ShadowModeStates { get; set; } = null!;
    public DbSet<SentinelShadowModeDetectionEntity> ShadowModeDetections { get; set; } = null!;
    public DbSet<SentinelLiveFireStateEntity> LiveFireStates { get; set; } = null!;
    public DbSet<SentinelLiveFireActionEntity> LiveFireActions { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<SentinelInboundIncidentEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.IncidentId).IsUnique();
            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.Uetr);
            entity.HasIndex(e => e.BankBrand);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.IsArmed);
            entity.HasIndex(e => e.IsViolation);
            entity.HasIndex(e => e.EscalationLevel);
            entity.HasIndex(e => e.RegulatorPackReady);
            entity.HasIndex(e => e.CreatedAtUtc);
            entity.HasIndex(e => new { e.BankBrand, e.Status });
            entity.HasIndex(e => new { e.IsArmed, e.SlaDueAtUtc });
            entity.HasIndex(e => new { e.IsViolation, e.EscalationLevel });

            entity.Property(e => e.Amount).HasPrecision(18, 4);
        });

        modelBuilder.Entity<SentinelInboundTransitionEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.TransitionedAtUtc);
            entity.HasIndex(e => new { e.IncidentId, e.TransitionedAtUtc });

            entity.HasOne(e => e.Incident)
                .WithMany(i => i.Transitions)
                .HasForeignKey(e => e.IncidentId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<SentinelInboundEvidenceEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.EvidenceId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.EvidenceType);
            entity.HasIndex(e => e.ContentHash);
            entity.HasIndex(e => e.ChainPosition);
            entity.HasIndex(e => e.CollectedAtUtc);
            entity.HasIndex(e => new { e.IncidentId, e.ChainPosition });

            entity.HasOne(e => e.Incident)
                .WithMany(i => i.Evidence)
                .HasForeignKey(e => e.IncidentId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<SentinelInboundNarrativeEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.NarrativeId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.Source);
            entity.HasIndex(e => e.BankBrand);
            entity.HasIndex(e => e.TextHash);
            entity.HasIndex(e => e.CapturedAtUtc);
            entity.HasIndex(e => new { e.IncidentId, e.CapturedAtUtc });

            entity.HasOne(e => e.Incident)
                .WithMany(i => i.Narratives)
                .HasForeignKey(e => e.IncidentId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<SentinelNarrativeChangeEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.ChangeId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.ChangeType);
            entity.HasIndex(e => e.ConfidenceScore);
            entity.HasIndex(e => e.TriggeredEscalation);
            entity.HasIndex(e => e.DetectedAtUtc);
            entity.HasIndex(e => new { e.ChangeType, e.ConfidenceScore });

            entity.HasOne(e => e.PreviousNarrative)
                .WithMany()
                .HasForeignKey(e => e.PreviousNarrativeId)
                .OnDelete(DeleteBehavior.NoAction);

            entity.HasOne(e => e.CurrentNarrative)
                .WithMany(n => n.Changes)
                .HasForeignKey(e => e.CurrentNarrativeId)
                .OnDelete(DeleteBehavior.NoAction);
        });

        modelBuilder.Entity<SentinelInboundEscalationEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.EscalationId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.Level);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.CreatedAtUtc);
            entity.HasIndex(e => new { e.IncidentId, e.Level });

            entity.HasOne(e => e.Incident)
                .WithMany(i => i.Escalations)
                .HasForeignKey(e => e.IncidentId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<SentinelBankLedgerInferenceEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.InferenceId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.LedgerType);
            entity.HasIndex(e => e.ConfidenceScore);
            entity.HasIndex(e => new { e.IncidentId, e.LedgerType });
        });

        modelBuilder.Entity<SentinelRegulatorBriefingEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.BriefingId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.BankBrand);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.GeneratedAtUtc);
            entity.HasIndex(e => new { e.IncidentId, e.BankBrand }).IsUnique();

            entity.HasOne(e => e.Incident)
                .WithMany(i => i.RegulatorBriefings)
                .HasForeignKey(e => e.IncidentId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<SentinelSubmissionEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.SubmissionId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.BankBrand);
            entity.HasIndex(e => e.Mode);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.PreparedAtUtc);
            entity.HasIndex(e => new { e.IncidentId, e.BankBrand });
            entity.HasIndex(e => new { e.Status, e.Mode });

            entity.HasOne(e => e.Incident)
                .WithMany(i => i.Submissions)
                .HasForeignKey(e => e.IncidentId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<SentinelInboundSignalEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.EventId).IsUnique();
            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.Uetr);
            entity.HasIndex(e => e.Source);
            entity.HasIndex(e => e.Processed);
            entity.HasIndex(e => e.OccurredAtUtc);
            entity.HasIndex(e => e.ReceivedAtUtc);
            entity.HasIndex(e => new { e.Processed, e.ReceivedAtUtc });

            entity.Property(e => e.Amount).HasPrecision(18, 4);
        });

        modelBuilder.Entity<SentinelShadowModeStateEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.UpdatedAtUtc);
        });

        modelBuilder.Entity<SentinelShadowModeDetectionEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.DetectionId).IsUnique();
            entity.HasIndex(e => e.CriterionType);
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.DetectedAtUtc);
            entity.HasIndex(e => new { e.CriterionType, e.DetectedAtUtc });
        });

        modelBuilder.Entity<SentinelLiveFireStateEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.UpdatedAtUtc);
        });

        modelBuilder.Entity<SentinelLiveFireActionEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.ActionId).IsUnique();
            entity.HasIndex(e => e.IncidentId);
            entity.HasIndex(e => e.EscalationLevel);
            entity.HasIndex(e => e.ActionType);
            entity.HasIndex(e => e.WasEnforced);
            entity.HasIndex(e => e.Mode);
            entity.HasIndex(e => e.CreatedAtUtc);
            entity.HasIndex(e => new { e.IncidentId, e.EscalationLevel });
            entity.HasIndex(e => new { e.WasEnforced, e.Mode });
        });
    }
}

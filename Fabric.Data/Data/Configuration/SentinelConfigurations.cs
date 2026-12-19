using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SentinelModuleEntities = Sentinel.Module.Entities;
using SentinelLedgerEntities = Sentinel.LedgerFinality.Entities;
using SentinelEscalationEntities = Sentinel.Escalation.Module.Data.Entities;
using SentinelInboundEntities = Sentinel.Inbound.Module.Data.Entities;
using SentinelWorkerModels = KoreNet.Sentinel.Worker.Models;
using SentinelCoreModels = Sentinel.Core.Models;
using SentinelCoreServices = Sentinel.Core.Services;

namespace Fabric.Data.Data.Configuration;

// ════════════════════════════════════════════════════════════════════════════
// Sentinel module family — entity configurations migrated from the six
// per-project PostgreSQL OnModelCreating blocks into the shared Fabric store.
// All tables land in schema "sentinel". Provider ports applied:
//   jsonb/text -> nvarchar(max)   bytea -> varbinary(max)
//   numeric -> decimal           IDENTITY ALWAYS -> IDENTITY
//   Primitive collections (List<string> etc.) map to JSON columns natively
//   under the SQL Server provider (was text[] on PostgreSQL).
// ════════════════════════════════════════════════════════════════════════════

// ── Sentinel.Module ─────────────────────────────────────────────────────────

public class SentinelTransactionConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.SentinelTransaction>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.SentinelTransaction> entity)
    {
        entity.ToTable("sentinel_transaction", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.Property(e => e.KoreId).IsRequired();
        entity.Property(e => e.Amount).HasPrecision(20, 4);
        entity.Property(e => e.StateVersion).IsConcurrencyToken();
        entity.Property(e => e.RowVersion).IsRowVersion();

        entity.HasMany(e => e.StateTransitions)
            .WithOne(e => e.Transaction)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasMany(e => e.ExternalObservations)
            .WithOne(e => e.Transaction)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasMany(e => e.SentinelEvents)
            .WithOne(e => e.Transaction)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasMany(e => e.ExpectedEvidences)
            .WithOne(e => e.Transaction)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasMany(e => e.EscalationTasks)
            .WithOne(e => e.Transaction)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class TransactionStateTransitionConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.TransactionStateTransition>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.TransactionStateTransition> entity)
    {
        entity.ToTable("transaction_state_transition", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.Property(e => e.RecordHash).IsRequired();

        entity.HasOne(e => e.Evidence)
            .WithMany()
            .HasForeignKey(e => e.EvidenceId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasOne(e => e.TimeoutEvidence)
            .WithMany()
            .HasForeignKey(e => e.TimeoutEvidenceId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class ExternalObservationConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.ExternalObservation>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.ExternalObservation> entity)
    {
        entity.ToTable("external_observation", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.Property(e => e.PayloadHash).IsRequired();
        entity.HasIndex(e => new { e.TransactionId, e.EvidenceType, e.PayloadHash })
            .IsUnique()
            .HasDatabaseName("IX_external_observation_dedup");
    }
}

public class SentinelEventConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.SentinelEvent>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.SentinelEvent> entity)
    {
        entity.ToTable("sentinel_event", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.Property(e => e.EventHash).IsRequired();
    }
}

public class ExpectedEvidenceConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.ExpectedEvidence>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.ExpectedEvidence> entity)
    {
        entity.ToTable("expected_evidence", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();

        entity.HasOne(e => e.ObservedEvidence)
            .WithMany()
            .HasForeignKey(e => e.ObservedEvidenceId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasOne(e => e.TimeoutBreachEvidence)
            .WithMany()
            .HasForeignKey(e => e.TimeoutBreachEvidenceId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasIndex(e => new { e.TransactionId, e.EvidenceType })
            .IsUnique()
            .HasDatabaseName("IX_expected_evidence_txn_type");
    }
}

public class EscalationTaskConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.EscalationTask>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.EscalationTask> entity)
    {
        entity.ToTable("escalation_task", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();

        entity.HasOne(e => e.TriggerEvidence)
            .WithMany()
            .HasForeignKey(e => e.TriggerEvidenceId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasOne(e => e.TriggerExpectedEvidence)
            .WithMany()
            .HasForeignKey(e => e.TriggerExpectedEvidenceId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasOne(e => e.IncidentPack)
            .WithMany()
            .HasForeignKey(e => e.IncidentPackId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class IncidentPackConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.IncidentPack>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.IncidentPack> entity)
    {
        entity.ToTable("incident_pack", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.Property(e => e.PackHash).IsRequired();
        entity.Property(e => e.JsonContent).IsRequired();
    }
}

public class DivergenceRecordConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.DivergenceRecord>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.DivergenceRecord> entity)
    {
        // Was schema "sentinel_internal" on PostgreSQL — folded into "sentinel".
        entity.ToTable("divergence_record", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.Property(e => e.Amount).HasPrecision(20, 4);
    }
}

public class SentinelPatternTrackerConfiguration : IEntityTypeConfiguration<SentinelModuleEntities.PatternTracker>
{
    public void Configure(EntityTypeBuilder<SentinelModuleEntities.PatternTracker> entity)
    {
        // Was schema "sentinel_internal" on PostgreSQL — folded into "sentinel".
        entity.ToTable("pattern_tracker", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => new { e.RailType, e.Counterparty, e.AmountBand, e.PatternType })
            .IsUnique()
            .HasDatabaseName("IX_pattern_tracker_composite");
    }
}

// ── Sentinel.LedgerFinality (was default schema "ledger_finality") ───────────

public class LedgerFinalityTransactionConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.LedgerFinalityTransaction>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.LedgerFinalityTransaction> entity)
    {
        entity.ToTable("transactions", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.KoreId).IsUnique();
        entity.HasIndex(e => e.Uetr);
        entity.HasIndex(e => e.Imad);
        entity.HasIndex(e => e.Omad);
        entity.HasIndex(e => e.CurrentState);
        entity.HasIndex(e => e.IsInViolation);
        entity.HasIndex(e => e.IsFrozen);
        entity.HasIndex(e => e.SenderBankCode);
        entity.HasIndex(e => e.ReceiverBankCode);
        entity.HasIndex(e => e.Corridor);
        entity.HasIndex(e => e.SettledAt);
        entity.HasIndex(e => new { e.CurrentState, e.IsInViolation });
        entity.HasIndex(e => new { e.ReceiverBankCode, e.CurrentState });

        entity.Property(e => e.KoreId).HasMaxLength(100).IsRequired();
        entity.Property(e => e.Uetr).HasMaxLength(50);
        entity.Property(e => e.Imad).HasMaxLength(50);
        entity.Property(e => e.Omad).HasMaxLength(50);
        entity.Property(e => e.Currency).HasMaxLength(10).IsRequired();
        entity.Property(e => e.SenderBankCode).HasMaxLength(20).IsRequired();
        entity.Property(e => e.ReceiverBankCode).HasMaxLength(20).IsRequired();
        entity.Property(e => e.Corridor).HasMaxLength(20).IsRequired();
        entity.Property(e => e.AccountType).HasMaxLength(50).IsRequired();
        entity.Property(e => e.RailType).HasMaxLength(50).IsRequired();
        entity.Property(e => e.FreezeReason).HasMaxLength(500);
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.StateChainHash).HasMaxLength(128);
        entity.Property(e => e.StateVersion).IsConcurrencyToken();
    }
}

public class LedgerStateTransitionConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.LedgerStateTransition>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.LedgerStateTransition> entity)
    {
        entity.ToTable("state_transitions", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.TransitionedAt);
        entity.HasIndex(e => new { e.TransactionId, e.TransitionedAt });

        entity.Property(e => e.KoreId).HasMaxLength(100).IsRequired();
        entity.Property(e => e.LickSignature).HasMaxLength(500).IsRequired();
        entity.Property(e => e.TransitionHash).HasMaxLength(128).IsRequired();
        entity.Property(e => e.PreviousTransitionHash).HasMaxLength(128);
        entity.Property(e => e.TransactionReference).HasMaxLength(100);
        entity.Property(e => e.TriggerEvidence).HasMaxLength(2000);
        entity.Property(e => e.EvidenceType).HasMaxLength(50);
        entity.Property(e => e.MetadataJson).HasColumnType("nvarchar(max)");

        entity.HasOne(e => e.Transaction)
            .WithMany(t => t.StateTransitions)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class PostingAttestationConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.PostingAttestation>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.PostingAttestation> entity)
    {
        entity.ToTable("posting_attestations", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.BankCode);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.SlaDeadline);
        entity.HasIndex(e => new { e.Status, e.SlaDeadline });

        entity.Property(e => e.BankCode).HasMaxLength(20).IsRequired();
        entity.Property(e => e.BankName).HasMaxLength(200).IsRequired();
        entity.Property(e => e.Statement).HasMaxLength(2000);
        entity.Property(e => e.IssuerType).HasMaxLength(20).IsRequired();
        entity.Property(e => e.IssuerId).HasMaxLength(100);
        entity.Property(e => e.IssuerName).HasMaxLength(200);
        entity.Property(e => e.BankSignature).HasMaxLength(500);
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.RecordHash).HasMaxLength(128);
        entity.Property(e => e.RawResponseJson).HasColumnType("nvarchar(max)");

        entity.HasOne(e => e.Transaction)
            .WithMany(t => t.PostingAttestations)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class HardSlaClockEntryConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.HardSlaClockEntry>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.HardSlaClockEntry> entity)
    {
        entity.ToTable("hard_sla_clock_entries", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.Deadline);
        entity.HasIndex(e => e.IsActive);
        entity.HasIndex(e => new { e.IsActive, e.Deadline });
        entity.HasIndex(e => new { e.DeadlineReached, e.ActionExecuted });

        entity.Property(e => e.SlaTier).HasMaxLength(20).IsRequired();
        entity.Property(e => e.ActionResult).HasMaxLength(2000);
        entity.Property(e => e.TargetEntity).HasMaxLength(200);
        entity.Property(e => e.TargetContactEmail).HasMaxLength(200);
        entity.Property(e => e.NoticeContent).HasMaxLength(5000);
        entity.Property(e => e.TreasuryInstructionId).HasMaxLength(100);
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();

        entity.HasOne(e => e.Transaction)
            .WithMany()
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class RegulatorBundleConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.RegulatorBundle>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.RegulatorBundle> entity)
    {
        entity.ToTable("regulator_bundles", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.BundleReference).IsUnique();
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.RegulatorCode);
        entity.HasIndex(e => e.TargetBankCode);

        entity.Property(e => e.RegulatorCode).HasMaxLength(20).IsRequired();
        entity.Property(e => e.RegulatorName).HasMaxLength(200).IsRequired();
        entity.Property(e => e.TargetBankCode).HasMaxLength(20).IsRequired();
        entity.Property(e => e.TargetBankName).HasMaxLength(200).IsRequired();
        entity.Property(e => e.BundleReference).HasMaxLength(100).IsRequired();
        entity.Property(e => e.LegalFraming).HasMaxLength(5000).IsRequired();
        entity.Property(e => e.TransactionTimelineJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.SettlementProofJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.BankAcknowledgementsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.MissingLedgerStepJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.PostingAttestationHistoryJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.SpendabilityTestResultsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.NarrativeLockHistoryJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.PatternCorrelationJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.CanonicalJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.SignedPdfBase64).HasColumnType("nvarchar(max)");
        entity.Property(e => e.PdfHash).HasMaxLength(128);
        entity.Property(e => e.SubmissionReference).HasMaxLength(100);
        entity.Property(e => e.AcknowledgementReference).HasMaxLength(100);
        entity.Property(e => e.AutoSubmissionHookUrl).HasMaxLength(500);
        entity.Property(e => e.AutoSubmissionResult).HasMaxLength(2000);
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.BundleHash).HasMaxLength(128).IsRequired();

        entity.HasOne(e => e.Transaction)
            .WithMany(t => t.RegulatorBundles)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class NarrativeLockConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.NarrativeLock>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.NarrativeLock> entity)
    {
        entity.ToTable("narrative_locks", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.BankCode);
        entity.HasIndex(e => e.NarrativeHash);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => new { e.TransactionId, e.SequenceNumber });

        entity.Property(e => e.BankCode).HasMaxLength(20).IsRequired();
        entity.Property(e => e.NarrativeText).HasMaxLength(5000).IsRequired();
        entity.Property(e => e.NarrativeHash).HasMaxLength(128).IsRequired();
        entity.Property(e => e.PriorNarrativeHash).HasMaxLength(128);
        entity.Property(e => e.DeltaExplanation).HasMaxLength(2000);
        entity.Property(e => e.NarrativeSource).HasMaxLength(50).IsRequired();
        entity.Property(e => e.NarrativeProvider).HasMaxLength(200);
        entity.Property(e => e.LickSignature).HasMaxLength(500);

        entity.HasOne(e => e.Transaction)
            .WithMany(t => t.NarrativeLocks)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class ReplaySettlementRecordConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.ReplaySettlementRecord>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.ReplaySettlementRecord> entity)
    {
        entity.ToTable("replay_settlement_records", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.ReplayReference).IsUnique();
        entity.HasIndex(e => e.InitiatedAt);

        entity.Property(e => e.ReplayReference).HasMaxLength(100).IsRequired();
        entity.Property(e => e.SettlementProof).HasMaxLength(200).IsRequired();
        entity.Property(e => e.SettlementProofType).HasMaxLength(50).IsRequired();
        entity.Property(e => e.FailureReason).HasMaxLength(2000);
        entity.Property(e => e.SuspenseLedgerDetailsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.NostroDetailsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.ClearingAccountsDetailsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.EvidenceCollectedJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.DiscrepanciesJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.ReportPdfBase64).HasColumnType("nvarchar(max)");
        entity.Property(e => e.ReportHash).HasMaxLength(128);
        entity.Property(e => e.InitiatedBy).HasMaxLength(200).IsRequired();
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();

        entity.HasOne(e => e.Transaction)
            .WithMany()
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class SpendabilityTestConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.SpendabilityTest>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.SpendabilityTest> entity)
    {
        entity.ToTable("spendability_tests", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.TestType);
        entity.HasIndex(e => e.Result);
        entity.HasIndex(e => new { e.TransactionId, e.TestType });

        entity.Property(e => e.TestCurrency).HasMaxLength(10);
        entity.Property(e => e.TestReferenceId).HasMaxLength(100);
        entity.Property(e => e.FailureReason).HasMaxLength(2000);
        entity.Property(e => e.FailureCode).HasMaxLength(50);
        entity.Property(e => e.RawResponseJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.RecordHash).HasMaxLength(128);

        entity.HasOne(e => e.Transaction)
            .WithMany(t => t.SpendabilityTests)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class LedgerFinalityPatternTrackerConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.PatternTracker>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.PatternTracker> entity)
    {
        entity.ToTable("pattern_trackers", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.PatternCode).IsUnique();
        entity.HasIndex(e => e.PatternType);
        entity.HasIndex(e => e.BankCode);
        entity.HasIndex(e => e.Corridor);
        entity.HasIndex(e => e.IsActive);
        entity.HasIndex(e => e.ConfidenceScore);
        entity.HasIndex(e => new { e.BankCode, e.PatternType });

        entity.Property(e => e.PatternCode).HasMaxLength(100).IsRequired();
        entity.Property(e => e.Description).HasMaxLength(2000).IsRequired();
        entity.Property(e => e.BankCode).HasMaxLength(20);
        entity.Property(e => e.BankName).HasMaxLength(200);
        entity.Property(e => e.Corridor).HasMaxLength(20);
        entity.Property(e => e.AccountType).HasMaxLength(50);
        entity.Property(e => e.Currency).HasMaxLength(10);
        entity.Property(e => e.ContributingTransactionIdsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.AnalysisDataJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();
    }
}

public class PatternExposureReportConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.PatternExposureReport>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.PatternExposureReport> entity)
    {
        entity.ToTable("pattern_exposure_reports", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.ReportReference).IsUnique();
        entity.HasIndex(e => e.TargetBankCode);
        entity.HasIndex(e => e.GeneratedAt);

        entity.Property(e => e.ReportReference).HasMaxLength(100).IsRequired();
        entity.Property(e => e.Title).HasMaxLength(500).IsRequired();
        entity.Property(e => e.TargetBankCode).HasMaxLength(20);
        entity.Property(e => e.TargetBankName).HasMaxLength(200);
        entity.Property(e => e.TargetCorridor).HasMaxLength(20);
        entity.Property(e => e.ExecutiveSummary).HasMaxLength(5000).IsRequired();
        entity.Property(e => e.PatternDetailsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.StatisticalAnalysisJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.RecommendationsJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.PdfBase64).HasColumnType("nvarchar(max)");
        entity.Property(e => e.PdfHash).HasMaxLength(128);
        entity.Property(e => e.RegulatorAckReference).HasMaxLength(100);
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.ReportHash).HasMaxLength(128).IsRequired();
    }
}

public class LedgerViolationEventConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.LedgerViolationEvent>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.LedgerViolationEvent> entity)
    {
        entity.ToTable("violation_events", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.ViolationType);
        entity.HasIndex(e => e.DetectedAt);
        entity.HasIndex(e => e.IsResolved);
        entity.HasIndex(e => e.ResponsibleBankCode);
        entity.HasIndex(e => new { e.ViolationType, e.IsResolved });

        entity.Property(e => e.ViolationCode).HasMaxLength(50).IsRequired();
        entity.Property(e => e.Description).HasMaxLength(2000).IsRequired();
        entity.Property(e => e.BreachedSla).HasMaxLength(50);
        entity.Property(e => e.ResponsibleBankCode).HasMaxLength(20);
        entity.Property(e => e.AcknowledgedBy).HasMaxLength(200);
        entity.Property(e => e.EvidenceJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();
        entity.Property(e => e.ResolutionDescription).HasMaxLength(2000);
        // TimeSpan? persisted as a round-trippable string — a `time` column
        // overflows past 24h and real SLA breaches run to days.
        entity.Property(e => e.SlaOverage)
            .HasConversion(
                v => v.HasValue ? v.Value.ToString() : null,
                v => v != null ? TimeSpan.Parse(v) : (TimeSpan?)null)
            .HasColumnType("nvarchar(max)");

        entity.HasOne(e => e.Transaction)
            .WithMany(t => t.ViolationEvents)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);

        entity.HasOne(e => e.RegulatorBundle)
            .WithMany(r => r.ViolationEvents)
            .HasForeignKey(e => e.RegulatorBundleId)
            .OnDelete(DeleteBehavior.SetNull);
    }
}

public class SentinelAutoActionLogConfiguration : IEntityTypeConfiguration<SentinelLedgerEntities.SentinelAutoActionLog>
{
    public void Configure(EntityTypeBuilder<SentinelLedgerEntities.SentinelAutoActionLog> entity)
    {
        entity.ToTable("auto_action_logs", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.ActionType);
        entity.HasIndex(e => e.InitiatedAt);
        entity.HasIndex(e => e.IsSuccessful);
        entity.HasIndex(e => new { e.ActionType, e.InitiatedAt });

        entity.Property(e => e.ActionCode).HasMaxLength(50).IsRequired();
        entity.Property(e => e.Description).HasMaxLength(2000).IsRequired();
        entity.Property(e => e.TriggerType).HasMaxLength(100).IsRequired();
        entity.Property(e => e.FailureReason).HasMaxLength(2000);
        entity.Property(e => e.TargetEntity).HasMaxLength(200);
        entity.Property(e => e.TargetContactEmail).HasMaxLength(200);
        entity.Property(e => e.ActionPayloadJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.ActionResultJson).HasColumnType("nvarchar(max)");
        entity.Property(e => e.NotifiedOperator).HasMaxLength(200);
        entity.Property(e => e.LickSignature).HasMaxLength(500);
        entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();

        entity.HasOne(e => e.Transaction)
            .WithMany(t => t.AutoActionLogs)
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

// ── Sentinel.Escalation.Module ───────────────────────────────────────────────

public class SentinelCaseEntityConfiguration : IEntityTypeConfiguration<SentinelEscalationEntities.SentinelCaseEntity>
{
    public void Configure(EntityTypeBuilder<SentinelEscalationEntities.SentinelCaseEntity> entity)
    {
        entity.ToTable("SentinelCases", "sentinel");
        entity.HasKey(e => e.Id);

        entity.HasIndex(e => e.KoreId).IsUnique().HasDatabaseName("IX_SentinelCases_KoreId");
        entity.HasIndex(e => e.CurrentTier).HasDatabaseName("IX_SentinelCases_Tier");
        entity.HasIndex(e => e.CurrentState).HasDatabaseName("IX_SentinelCases_State");
        entity.HasIndex(e => e.SlaDeadlineAtUtc).HasDatabaseName("IX_SentinelCases_SlaDeadlineAtUtc");
        entity.HasIndex(e => e.Bank).HasDatabaseName("IX_SentinelCases_Bank");
        entity.HasIndex(e => e.Currency).HasDatabaseName("IX_SentinelCases_Currency");
        entity.HasIndex(e => e.Materiality).HasDatabaseName("IX_SentinelCases_Materiality");
        entity.HasIndex(e => new { e.CurrentState, e.CurrentTier, e.SlaDeadlineAtUtc }).HasDatabaseName("IX_SentinelCases_State_Tier_SlaDeadline");
        entity.HasIndex(e => new { e.Bank, e.CurrentState, e.CurrentTier }).HasDatabaseName("IX_SentinelCases_Bank_State_Tier");
        entity.HasIndex(e => e.CorrelationId).HasDatabaseName("IX_SentinelCases_CorrelationId");
        entity.HasIndex(e => e.IsTerminal).HasDatabaseName("IX_SentinelCases_IsTerminal");

        entity.Property(e => e.AckStatus).HasConversion<string>();
        entity.Property(e => e.CurrentState).HasConversion<string>();
        entity.Property(e => e.LastResponseClassification).HasConversion<string>();
        entity.Property(e => e.Materiality).HasConversion<string>();
    }
}

public class SentinelEscalationEventEntityConfiguration : IEntityTypeConfiguration<SentinelEscalationEntities.SentinelEscalationEventEntity>
{
    public void Configure(EntityTypeBuilder<SentinelEscalationEntities.SentinelEscalationEventEntity> entity)
    {
        entity.ToTable("SentinelEscalationEvents", "sentinel");
        entity.HasKey(e => e.Id);

        entity.HasIndex(e => e.EventId).IsUnique().HasDatabaseName("IX_SentinelEscalationEvents_EventId");
        entity.HasIndex(e => e.KoreId).HasDatabaseName("IX_SentinelEscalationEvents_KoreId");
        entity.HasIndex(e => e.CaseId).HasDatabaseName("IX_SentinelEscalationEvents_CaseId");
        entity.HasIndex(e => e.TimestampUtc).HasDatabaseName("IX_SentinelEscalationEvents_TimestampUtc");
        entity.HasIndex(e => e.CorrelationId).HasDatabaseName("IX_SentinelEscalationEvents_CorrelationId");
        entity.HasIndex(e => e.RequestId).HasDatabaseName("IX_SentinelEscalationEvents_RequestId");

        entity.Property(e => e.ActorType).HasConversion<string>();
        entity.Property(e => e.PreviousState).HasConversion<string>();
        entity.Property(e => e.NewState).HasConversion<string>();

        entity.HasOne(e => e.Case)
            .WithMany(c => c.Events)
            .HasForeignKey(e => e.CaseId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class SentinelTimerEntityConfiguration : IEntityTypeConfiguration<SentinelEscalationEntities.SentinelTimerEntity>
{
    public void Configure(EntityTypeBuilder<SentinelEscalationEntities.SentinelTimerEntity> entity)
    {
        entity.ToTable("SentinelTimers", "sentinel");
        entity.HasKey(e => e.Id);

        entity.HasIndex(e => e.KoreId).HasDatabaseName("IX_SentinelTimers_KoreId");
        entity.HasIndex(e => e.CaseId).HasDatabaseName("IX_SentinelTimers_CaseId");
        entity.HasIndex(e => e.DueAtUtc).HasDatabaseName("IX_SentinelTimers_DueAtUtc");
        entity.HasIndex(e => new { e.IsProcessed, e.IsCancelled, e.DueAtUtc }).HasDatabaseName("IX_SentinelTimers_Pending");

        entity.HasOne(e => e.Case)
            .WithMany(c => c.Timers)
            .HasForeignKey(e => e.CaseId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

// ── Sentinel.Inbound.Module ──────────────────────────────────────────────────
// Column names/types come from the data annotations on the entities (moved
// verbatim); these classes port the indexes, relationships, and schema that
// were defined in SentinelInboundDbContext.OnModelCreating.

public class SentinelInboundIncidentEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelInboundIncidentEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelInboundIncidentEntity> entity)
    {
        entity.ToTable("sentinel_inbound_incidents", "sentinel");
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
    }
}

public class SentinelInboundTransitionEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelInboundTransitionEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelInboundTransitionEntity> entity)
    {
        entity.ToTable("sentinel_inbound_transitions", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.IncidentId);
        entity.HasIndex(e => e.TransitionedAtUtc);
        entity.HasIndex(e => new { e.IncidentId, e.TransitionedAtUtc });
        entity.HasOne(e => e.Incident)
            .WithMany(i => i.Transitions)
            .HasForeignKey(e => e.IncidentId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class SentinelInboundEvidenceEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelInboundEvidenceEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelInboundEvidenceEntity> entity)
    {
        entity.ToTable("sentinel_inbound_evidence", "sentinel");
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
    }
}

public class SentinelInboundNarrativeEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelInboundNarrativeEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelInboundNarrativeEntity> entity)
    {
        entity.ToTable("sentinel_inbound_narratives", "sentinel");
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
    }
}

public class SentinelNarrativeChangeEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelNarrativeChangeEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelNarrativeChangeEntity> entity)
    {
        entity.ToTable("sentinel_narrative_changes", "sentinel");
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
    }
}

public class SentinelInboundEscalationEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelInboundEscalationEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelInboundEscalationEntity> entity)
    {
        entity.ToTable("sentinel_inbound_escalations", "sentinel");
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
    }
}

public class SentinelBankLedgerInferenceEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelBankLedgerInferenceEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelBankLedgerInferenceEntity> entity)
    {
        entity.ToTable("sentinel_bank_ledger_inferences", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.InferenceId).IsUnique();
        entity.HasIndex(e => e.IncidentId);
        entity.HasIndex(e => e.LedgerType);
        entity.HasIndex(e => e.ConfidenceScore);
        entity.HasIndex(e => new { e.IncidentId, e.LedgerType });
    }
}

public class SentinelRegulatorBriefingEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelRegulatorBriefingEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelRegulatorBriefingEntity> entity)
    {
        entity.ToTable("sentinel_regulator_briefings", "sentinel");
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
    }
}

public class SentinelSubmissionEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelSubmissionEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelSubmissionEntity> entity)
    {
        entity.ToTable("sentinel_submissions", "sentinel");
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
    }
}

public class SentinelInboundSignalEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelInboundSignalEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelInboundSignalEntity> entity)
    {
        entity.ToTable("sentinel_inbound_signals", "sentinel");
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
    }
}

public class SentinelShadowModeStateEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelShadowModeStateEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelShadowModeStateEntity> entity)
    {
        entity.ToTable("sentinel_shadow_mode_states", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.UpdatedAtUtc);
    }
}

public class SentinelShadowModeDetectionEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelShadowModeDetectionEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelShadowModeDetectionEntity> entity)
    {
        entity.ToTable("sentinel_shadow_mode_detections", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.DetectionId).IsUnique();
        entity.HasIndex(e => e.CriterionType);
        entity.HasIndex(e => e.IncidentId);
        entity.HasIndex(e => e.KoreId);
        entity.HasIndex(e => e.DetectedAtUtc);
        entity.HasIndex(e => new { e.CriterionType, e.DetectedAtUtc });
    }
}

public class SentinelLiveFireStateEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelLiveFireStateEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelLiveFireStateEntity> entity)
    {
        entity.ToTable("sentinel_live_fire_states", "sentinel");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.UpdatedAtUtc);
    }
}

public class SentinelLiveFireActionEntityConfiguration : IEntityTypeConfiguration<SentinelInboundEntities.SentinelLiveFireActionEntity>
{
    public void Configure(EntityTypeBuilder<SentinelInboundEntities.SentinelLiveFireActionEntity> entity)
    {
        entity.ToTable("sentinel_live_fire_actions", "sentinel");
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
    }
}

// ── KoreNet.Sentinel.Worker ──────────────────────────────────────────────────

public class PaymentVisibilityStateConfiguration : IEntityTypeConfiguration<SentinelWorkerModels.PaymentVisibilityState>
{
    public void Configure(EntityTypeBuilder<SentinelWorkerModels.PaymentVisibilityState> entity)
    {
        entity.ToTable("payment_visibility_state", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).UseIdentityColumn();

        entity.HasIndex(e => e.KoreId).IsUnique();
        entity.HasIndex(e => e.TransferId);
        entity.HasIndex(e => new { e.Rail, e.Bank });
        entity.HasIndex(e => e.SettlementStatus);
        entity.HasIndex(e => e.VisibilityStatus);
        entity.HasIndex(e => e.NextEscalationAt);
        entity.HasIndex(e => e.FirstCreditConfirmedAt);
        entity.HasIndex(e => e.CreatedAt);

        entity.Property(e => e.EvidenceRefs).HasColumnType("nvarchar(max)");
    }
}

public class EscalationEventLogConfiguration : IEntityTypeConfiguration<SentinelWorkerModels.EscalationEventLog>
{
    public void Configure(EntityTypeBuilder<SentinelWorkerModels.EscalationEventLog> entity)
    {
        entity.ToTable("escalation_event_log", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).UseIdentityColumn();

        entity.HasIndex(e => e.KoreId);
        entity.HasIndex(e => new { e.KoreId, e.Level });
        entity.HasIndex(e => e.SentAt);
        entity.HasIndex(e => e.Channel);

        entity.Property(e => e.Payload).HasColumnType("nvarchar(max)");
    }
}

// ── Sentinel.Core ────────────────────────────────────────────────────────────
// Column constraints mirror Sentinel.Core.Data.SentinelDbContext.OnModelCreating.
// Primitive List<string> properties map to JSON columns under SQL Server
// (they were text[] on PostgreSQL); computed/dictionary members stay ignored.

public class SentinelCoreBondConfiguration : IEntityTypeConfiguration<SentinelCoreModels.Bond>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.Bond> entity)
    {
        entity.ToTable("Bonds", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Type).IsRequired().HasMaxLength(50);
        entity.Property(e => e.Value).HasPrecision(18, 4);
        entity.Property(e => e.Beneficiary).IsRequired().HasMaxLength(255);
        entity.Property(e => e.Guarantor).IsRequired().HasMaxLength(255);
        entity.HasIndex(e => e.Type);
        entity.HasIndex(e => e.IsActive);
    }
}

public class SentinelCoreVaultAccountConfiguration : IEntityTypeConfiguration<SentinelCoreModels.VaultAccount>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.VaultAccount> entity)
    {
        entity.ToTable("VaultAccounts", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Address).IsRequired().HasMaxLength(255);
        entity.Property(e => e.Balance).HasPrecision(18, 4);
        entity.Property(e => e.Name).IsRequired().HasMaxLength(100);
        entity.HasIndex(e => e.Address).IsUnique();
    }
}

public class SentinelCoreMultisigApprovalConfiguration : IEntityTypeConfiguration<SentinelCoreModels.MultisigApproval>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.MultisigApproval> entity)
    {
        entity.ToTable("MultisigApprovals", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Amount).HasPrecision(18, 4);
        entity.Property(e => e.TransactionType).IsRequired().HasMaxLength(50);
        entity.HasIndex(e => e.CreatedAt);
        entity.Ignore(e => e.IsApproved);
    }
}

public class SentinelCoreVaultPairingConfiguration : IEntityTypeConfiguration<SentinelCoreModels.VaultPairing>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.VaultPairing> entity)
    {
        entity.ToTable("VaultPairings", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.VaultId).IsRequired().HasMaxLength(255);
        entity.Property(e => e.ExternalAccountId).IsRequired().HasMaxLength(255);
        entity.Property(e => e.Provider).IsRequired().HasMaxLength(50);
        entity.HasIndex(e => new { e.VaultId, e.ExternalAccountId }).IsUnique();
    }
}

public class SentinelCoreApiKeyConfiguration : IEntityTypeConfiguration<SentinelCoreModels.ApiKey>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.ApiKey> entity)
    {
        entity.ToTable("ApiKeys", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.KeyId).IsRequired().HasMaxLength(255);
        entity.Property(e => e.KeyHash).IsRequired().HasMaxLength(255);
        entity.Property(e => e.Name).IsRequired().HasMaxLength(100);
        entity.Property(e => e.Module).IsRequired().HasMaxLength(50);
        entity.Property(e => e.KeyValue).IsRequired().HasMaxLength(255);
        entity.Property(e => e.KeyPreview).HasMaxLength(8);
        entity.Property(e => e.CreatedBy).IsRequired().HasMaxLength(100);
        entity.Property(e => e.Environment).IsRequired().HasMaxLength(50);
        entity.HasIndex(e => e.KeyHash).IsUnique();
        entity.HasIndex(e => e.Module);
        entity.HasIndex(e => e.KeyId).IsUnique();
        entity.Ignore(e => e.Permissions);
    }
}

public class SentinelCoreUserIdentityConfiguration : IEntityTypeConfiguration<SentinelCoreModels.UserIdentity>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.UserIdentity> entity)
    {
        entity.ToTable("UserIdentities", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Username).IsRequired().HasMaxLength(100);
        entity.Property(e => e.Email).IsRequired().HasMaxLength(255);
        entity.HasIndex(e => e.Username).IsUnique();
        entity.HasIndex(e => e.Email).IsUnique();
        entity.Ignore(e => e.Claims);
    }
}

public class SentinelCoreAccessPermissionConfiguration : IEntityTypeConfiguration<SentinelCoreModels.AccessPermission>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.AccessPermission> entity)
    {
        entity.ToTable("AccessPermissions", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Resource).IsRequired().HasMaxLength(100);
        entity.Property(e => e.Action).IsRequired().HasMaxLength(50);
        entity.Property(e => e.Role).IsRequired().HasMaxLength(50);
        entity.HasIndex(e => new { e.Role, e.Resource, e.Action }).IsUnique();
    }
}

public class SentinelCoreKcsaSasginIntegrationConfiguration : IEntityTypeConfiguration<SentinelCoreModels.KCSASasginIntegration>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.KCSASasginIntegration> entity)
    {
        entity.ToTable("KCSASasginIntegrations", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.FilePath).IsRequired().HasMaxLength(500);
        entity.Property(e => e.AvailableBalance).HasPrecision(18, 4);
    }
}

public class SentinelCoreEmergencyPaymentRequestConfiguration : IEntityTypeConfiguration<SentinelCoreModels.EmergencyPaymentRequest>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.EmergencyPaymentRequest> entity)
    {
        entity.ToTable("EmergencyPaymentRequests", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Amount).HasPrecision(18, 4);
        entity.Property(e => e.Currency).IsRequired().HasMaxLength(3);
        entity.Property(e => e.Destination).IsRequired().HasMaxLength(100);
        entity.Property(e => e.DestinationAccount).IsRequired().HasMaxLength(100);
        entity.Property(e => e.EmergencyReason).IsRequired().HasMaxLength(500);
        entity.Property(e => e.RequestedBy).IsRequired().HasMaxLength(100);
        entity.Property(e => e.Status).IsRequired().HasMaxLength(50);
        entity.Property(e => e.CreatedAt).IsRequired();
        entity.Property(e => e.ExpiresAt).IsRequired();
        entity.Ignore(e => e.IsApproved);
        entity.Ignore(e => e.IsExpired);
    }
}

public class SentinelCoreProductionTraceRecordConfiguration : IEntityTypeConfiguration<SentinelCoreModels.ProductionTraceRecord>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.ProductionTraceRecord> entity)
    {
        entity.ToTable("ProductionTraceRecords", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.TraceId).IsRequired().HasMaxLength(100);
        entity.Property(e => e.MT103Reference).IsRequired().HasMaxLength(100);
        entity.Property(e => e.TransactionId).IsRequired().HasMaxLength(100);
        entity.Property(e => e.Amount).HasPrecision(18, 4);
        entity.Property(e => e.Status).IsRequired().HasMaxLength(50);
        entity.Property(e => e.TracedAt).IsRequired();
    }
}

public class SentinelCoreOperatorConfiguration : IEntityTypeConfiguration<SentinelCoreModels.SentinelOperator>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.SentinelOperator> entity)
    {
        entity.ToTable("SentinelOperators", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.KoreId).IsRequired().HasMaxLength(34);
        entity.Property(e => e.OperatorName).IsRequired().HasMaxLength(255);
        entity.Property(e => e.Email).IsRequired().HasMaxLength(255);
        entity.Property(e => e.ServicePrincipalId).HasMaxLength(255);
        entity.Property(e => e.AppRegistrationId).HasMaxLength(255);
        entity.Property(e => e.ApprovedBy).HasMaxLength(255);
        entity.Property(e => e.DisabledBy).HasMaxLength(255);
        entity.Property(e => e.DisabledReason).HasMaxLength(1000);
        entity.HasIndex(e => e.KoreId).IsUnique();
        entity.HasIndex(e => e.Email);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.OperatorType);
        entity.HasIndex(e => e.IsAllowedOperator);
        entity.HasIndex(e => e.CreatedAt);
        entity.Ignore(e => e.Roles);
        entity.Ignore(e => e.AssociatedKoreIdentities);
    }
}

public class AuditSentinelCoreOperatorConfiguration : IEntityTypeConfiguration<SentinelCoreModels.AuditSentinelOperator>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.AuditSentinelOperator> entity)
    {
        entity.ToTable("AuditSentinelOperators", "sentinel");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.KoreId).IsRequired().HasMaxLength(34);
        entity.Property(e => e.OperatorName).IsRequired().HasMaxLength(255);
        entity.Property(e => e.ActionDetails).HasMaxLength(2000);
        entity.Property(e => e.PerformedBy).IsRequired().HasMaxLength(255);
        entity.Property(e => e.PerformedByKoreId).HasMaxLength(34);
        entity.Property(e => e.PreviousStatus).HasMaxLength(50);
        entity.Property(e => e.NewStatus).HasMaxLength(50);
        entity.Property(e => e.KrptActionId).HasMaxLength(100);
        entity.Property(e => e.KrptActionSummary).HasMaxLength(2000);
        entity.Property(e => e.AnomalyDetails).HasMaxLength(2000);
        entity.Property(e => e.IpAddress).HasMaxLength(50);
        entity.Property(e => e.UserAgent).HasMaxLength(500);
        entity.HasIndex(e => e.OperatorId);
        entity.HasIndex(e => e.Action);
        entity.HasIndex(e => e.PerformedAt);
        entity.HasIndex(e => e.AnomalyDetected);
        entity.HasIndex(e => new { e.OperatorId, e.PerformedAt });
        entity.Ignore(e => e.RevokedRoles);
        entity.Ignore(e => e.RevokedApiKeys);
        entity.Ignore(e => e.RevokedAccessTokens);
    }
}

// Key-only tables from the original Core context (no extra config was defined).
public class SentinelCoreFamilyDirectorEntityConfiguration : IEntityTypeConfiguration<SentinelCoreModels.FamilyDirectorEntity>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.FamilyDirectorEntity> entity)
    {
        entity.ToTable("FamilyDirectorEntities", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

public class SentinelCoreAlertDefinitionConfiguration : IEntityTypeConfiguration<SentinelCoreServices.AlertDefinition>
{
    public void Configure(EntityTypeBuilder<SentinelCoreServices.AlertDefinition> entity)
    {
        entity.ToTable("AlertDefinitions", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

public class SentinelCoreTriggerDefinitionConfiguration : IEntityTypeConfiguration<SentinelCoreServices.TriggerDefinition>
{
    public void Configure(EntityTypeBuilder<SentinelCoreServices.TriggerDefinition> entity)
    {
        entity.ToTable("TriggerDefinitions", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

public class SentinelCoreAlertExecutionConfiguration : IEntityTypeConfiguration<SentinelCoreServices.AlertExecution>
{
    public void Configure(EntityTypeBuilder<SentinelCoreServices.AlertExecution> entity)
    {
        entity.ToTable("AlertExecutions", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

public class SentinelCoreTriggerExecutionConfiguration : IEntityTypeConfiguration<SentinelCoreServices.TriggerExecution>
{
    public void Configure(EntityTypeBuilder<SentinelCoreServices.TriggerExecution> entity)
    {
        entity.ToTable("TriggerExecutions", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

public class SentinelCoreWatchlistEntityConfiguration : IEntityTypeConfiguration<SentinelCoreServices.WatchlistEntity>
{
    public void Configure(EntityTypeBuilder<SentinelCoreServices.WatchlistEntity> entity)
    {
        entity.ToTable("WatchlistEntities", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

public class SentinelCoreSuspiciousActivityConfiguration : IEntityTypeConfiguration<SentinelCoreModels.SuspiciousActivity>
{
    public void Configure(EntityTypeBuilder<SentinelCoreModels.SuspiciousActivity> entity)
    {
        entity.ToTable("SuspiciousActivities", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

public class SentinelCoreRemediationExecutionConfiguration : IEntityTypeConfiguration<SentinelCoreServices.RemediationExecution>
{
    public void Configure(EntityTypeBuilder<SentinelCoreServices.RemediationExecution> entity)
    {
        entity.ToTable("RemediationExecutions", "sentinel");
        entity.HasKey(e => e.Id);
    }
}

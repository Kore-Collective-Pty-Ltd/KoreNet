using Microsoft.EntityFrameworkCore;
using Sentinel.LedgerFinality.Entities;

namespace Sentinel.LedgerFinality.Data;

/// <summary>
/// Database context for Ledger Finality Enforcement System.
/// Manages all entities related to ledger state tracking, attestations, violations, and auto-execution.
/// </summary>
public class LedgerFinalityDbContext : DbContext
{
    public LedgerFinalityDbContext(DbContextOptions<LedgerFinalityDbContext> options) : base(options)
    {
    }

    // Core transaction tracking
    public DbSet<LedgerFinalityTransaction> Transactions { get; set; } = null!;
    public DbSet<LedgerStateTransition> StateTransitions { get; set; } = null!;
    
    // Phase 2: Posting Attestation
    public DbSet<PostingAttestation> PostingAttestations { get; set; } = null!;
    
    // Phase 3: Hard SLA Clock
    public DbSet<HardSlaClockEntry> HardSlaClockEntries { get; set; } = null!;
    
    // Phase 4: Regulator Bundle
    public DbSet<RegulatorBundle> RegulatorBundles { get; set; } = null!;
    
    // Phase 5: Narrative Lock
    public DbSet<NarrativeLock> NarrativeLocks { get; set; } = null!;
    
    // Phase 6: Replay Settlement
    public DbSet<ReplaySettlementRecord> ReplaySettlementRecords { get; set; } = null!;
    
    // Phase 7: Spendability Tests
    public DbSet<SpendabilityTest> SpendabilityTests { get; set; } = null!;
    
    // Phase 8: Pattern Tracking
    public DbSet<PatternTracker> PatternTrackers { get; set; } = null!;
    public DbSet<PatternExposureReport> PatternExposureReports { get; set; } = null!;
    
    // Violation Events
    public DbSet<LedgerViolationEvent> ViolationEvents { get; set; } = null!;
    
    // Phase 9: Auto-Execution Logs
    public DbSet<SentinelAutoActionLog> AutoActionLogs { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // Set schema
        modelBuilder.HasDefaultSchema("ledger_finality");

        // LedgerFinalityTransaction configuration
        modelBuilder.Entity<LedgerFinalityTransaction>(entity =>
        {
            entity.ToTable("transactions");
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
        });

        // LedgerStateTransition configuration
        modelBuilder.Entity<LedgerStateTransition>(entity =>
        {
            entity.ToTable("state_transitions");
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
            entity.Property(e => e.MetadataJson).HasColumnType("jsonb");
            
            entity.HasOne(e => e.Transaction)
                .WithMany(t => t.StateTransitions)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        // PostingAttestation configuration
        modelBuilder.Entity<PostingAttestation>(entity =>
        {
            entity.ToTable("posting_attestations");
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
            entity.Property(e => e.RawResponseJson).HasColumnType("jsonb");
            
            entity.HasOne(e => e.Transaction)
                .WithMany(t => t.PostingAttestations)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        // HardSlaClockEntry configuration
        modelBuilder.Entity<HardSlaClockEntry>(entity =>
        {
            entity.ToTable("hard_sla_clock_entries");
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
        });

        // RegulatorBundle configuration
        modelBuilder.Entity<RegulatorBundle>(entity =>
        {
            entity.ToTable("regulator_bundles");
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
            entity.Property(e => e.TransactionTimelineJson).HasColumnType("jsonb");
            entity.Property(e => e.SettlementProofJson).HasColumnType("jsonb");
            entity.Property(e => e.BankAcknowledgementsJson).HasColumnType("jsonb");
            entity.Property(e => e.MissingLedgerStepJson).HasColumnType("jsonb");
            entity.Property(e => e.PostingAttestationHistoryJson).HasColumnType("jsonb");
            entity.Property(e => e.SpendabilityTestResultsJson).HasColumnType("jsonb");
            entity.Property(e => e.NarrativeLockHistoryJson).HasColumnType("jsonb");
            entity.Property(e => e.PatternCorrelationJson).HasColumnType("jsonb");
            entity.Property(e => e.CanonicalJson).HasColumnType("jsonb");
            entity.Property(e => e.SignedPdfBase64).HasColumnType("text");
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
        });

        // NarrativeLock configuration
        modelBuilder.Entity<NarrativeLock>(entity =>
        {
            entity.ToTable("narrative_locks");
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
        });

        // ReplaySettlementRecord configuration
        modelBuilder.Entity<ReplaySettlementRecord>(entity =>
        {
            entity.ToTable("replay_settlement_records");
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.TransactionId);
            entity.HasIndex(e => e.ReplayReference).IsUnique();
            entity.HasIndex(e => e.InitiatedAt);
            
            entity.Property(e => e.ReplayReference).HasMaxLength(100).IsRequired();
            entity.Property(e => e.SettlementProof).HasMaxLength(200).IsRequired();
            entity.Property(e => e.SettlementProofType).HasMaxLength(50).IsRequired();
            entity.Property(e => e.FailureReason).HasMaxLength(2000);
            entity.Property(e => e.SuspenseLedgerDetailsJson).HasColumnType("jsonb");
            entity.Property(e => e.NostroDetailsJson).HasColumnType("jsonb");
            entity.Property(e => e.ClearingAccountsDetailsJson).HasColumnType("jsonb");
            entity.Property(e => e.EvidenceCollectedJson).HasColumnType("jsonb");
            entity.Property(e => e.DiscrepanciesJson).HasColumnType("jsonb");
            entity.Property(e => e.ReportPdfBase64).HasColumnType("text");
            entity.Property(e => e.ReportHash).HasMaxLength(128);
            entity.Property(e => e.InitiatedBy).HasMaxLength(200).IsRequired();
            entity.Property(e => e.LickSignature).HasMaxLength(500);
            entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();
            
            entity.HasOne(e => e.Transaction)
                .WithMany()
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        // SpendabilityTest configuration
        modelBuilder.Entity<SpendabilityTest>(entity =>
        {
            entity.ToTable("spendability_tests");
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.TransactionId);
            entity.HasIndex(e => e.TestType);
            entity.HasIndex(e => e.Result);
            entity.HasIndex(e => new { e.TransactionId, e.TestType });
            
            entity.Property(e => e.TestCurrency).HasMaxLength(10);
            entity.Property(e => e.TestReferenceId).HasMaxLength(100);
            entity.Property(e => e.FailureReason).HasMaxLength(2000);
            entity.Property(e => e.FailureCode).HasMaxLength(50);
            entity.Property(e => e.RawResponseJson).HasColumnType("jsonb");
            entity.Property(e => e.LickSignature).HasMaxLength(500);
            entity.Property(e => e.RecordHash).HasMaxLength(128);
            
            entity.HasOne(e => e.Transaction)
                .WithMany(t => t.SpendabilityTests)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        // PatternTracker configuration
        modelBuilder.Entity<PatternTracker>(entity =>
        {
            entity.ToTable("pattern_trackers");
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
            entity.Property(e => e.ContributingTransactionIdsJson).HasColumnType("jsonb");
            entity.Property(e => e.AnalysisDataJson).HasColumnType("jsonb");
            entity.Property(e => e.LickSignature).HasMaxLength(500);
            // TimeOfDayStart/End are nvarchar in the DB (like violation_events.SlaOverage);
            // reading them as `time` throws InvalidCastException(String -> TimeSpan).
            entity.Property(e => e.TimeOfDayStart)
                .HasConversion(
                    v => v.HasValue ? v.Value.ToString() : null,
                    v => v != null ? TimeSpan.Parse(v) : (TimeSpan?)null)
                .HasColumnType("nvarchar(max)");
            entity.Property(e => e.TimeOfDayEnd)
                .HasConversion(
                    v => v.HasValue ? v.Value.ToString() : null,
                    v => v != null ? TimeSpan.Parse(v) : (TimeSpan?)null)
                .HasColumnType("nvarchar(max)");
            entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();
        });

        // PatternExposureReport configuration
        modelBuilder.Entity<PatternExposureReport>(entity =>
        {
            entity.ToTable("pattern_exposure_reports");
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
            entity.Property(e => e.PatternDetailsJson).HasColumnType("jsonb");
            entity.Property(e => e.StatisticalAnalysisJson).HasColumnType("jsonb");
            entity.Property(e => e.RecommendationsJson).HasColumnType("jsonb");
            entity.Property(e => e.PdfBase64).HasColumnType("text");
            entity.Property(e => e.PdfHash).HasMaxLength(128);
            entity.Property(e => e.RegulatorAckReference).HasMaxLength(100);
            entity.Property(e => e.LickSignature).HasMaxLength(500);
            entity.Property(e => e.ReportHash).HasMaxLength(128).IsRequired();
        });

        // LedgerViolationEvent configuration
        modelBuilder.Entity<LedgerViolationEvent>(entity =>
        {
            entity.ToTable("violation_events");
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
            entity.Property(e => e.EvidenceJson).HasColumnType("jsonb");
            entity.Property(e => e.LickSignature).HasMaxLength(500);
            entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();
            entity.Property(e => e.ResolutionDescription).HasMaxLength(2000);
            // SlaOverage is nvarchar in the DB but TimeSpan? in the model — EF would
            // otherwise send a `time` parameter which overflows beyond 24h (real
            // SLA breaches run to days). Persist as a round-trippable string.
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
        });

        // SentinelAutoActionLog configuration
        modelBuilder.Entity<SentinelAutoActionLog>(entity =>
        {
            entity.ToTable("auto_action_logs");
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
            entity.Property(e => e.ActionPayloadJson).HasColumnType("jsonb");
            entity.Property(e => e.ActionResultJson).HasColumnType("jsonb");
            entity.Property(e => e.NotifiedOperator).HasMaxLength(200);
            entity.Property(e => e.LickSignature).HasMaxLength(500);
            entity.Property(e => e.RecordHash).HasMaxLength(128).IsRequired();
            
            entity.HasOne(e => e.Transaction)
                .WithMany(t => t.AutoActionLogs)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Cascade);
        });
    }
}

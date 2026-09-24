using System;
using Microsoft.EntityFrameworkCore;
using MLG.AnomalyHunt.Module.Entities;

namespace MLG.AnomalyHunt.Module.Data
{
    /// <summary>
    /// Database context for MLG Anomaly Hunt module
    /// Uses PostgreSQL with JSONB support for complex nested objects
    /// </summary>
    public class MLGAnomalyHuntDbContext : DbContext
    {
        public MLGAnomalyHuntDbContext(DbContextOptions<MLGAnomalyHuntDbContext> options) : base(options)
        {
        }

        public DbSet<MLGAccountEntity> Accounts { get; set; }
        public DbSet<MLGTransactionEntity> Transactions { get; set; }
        public DbSet<MLGStatusEventEntity> StatusEvents { get; set; }
        public DbSet<MLGNotificationEntity> Notifications { get; set; }
        public DbSet<MLGRejectionEntity> Rejections { get; set; }
        public DbSet<MLGCreditEntity> Credits { get; set; }
        public DbSet<MLGEvidenceArtifactEntity> EvidenceArtifacts { get; set; }
        public DbSet<MLGCaseEntity> Cases { get; set; }
        public DbSet<MLGCaseTimelineEventEntity> CaseTimelineEvents { get; set; }
        public DbSet<MLGCorrelationEntity> Correlations { get; set; }
        public DbSet<MLGIngestionJobEntity> IngestionJobs { get; set; }
        public DbSet<MLGDetectionRunEntity> DetectionRuns { get; set; }

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            // Account configuration
            modelBuilder.Entity<MLGAccountEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.AccountId).IsUnique();
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.EntityName);
                entity.HasIndex(e => e.AccountToken);
                entity.HasIndex(e => e.AccountType);
                entity.HasIndex(e => e.IsIOLTA);
                entity.HasIndex(e => e.IsTrustAccount);
                entity.HasIndex(e => new { e.BankCode, e.AccountType });
                entity.HasIndex(e => new { e.IsIOLTA, e.IsTrustAccount });
            });

            // Transaction configuration
            modelBuilder.Entity<MLGTransactionEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TransactionId).IsUnique();
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.AccountId);
                entity.HasIndex(e => e.Direction);
                entity.HasIndex(e => e.ValueDate);
                entity.HasIndex(e => e.BookingDate);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.IMAD);
                entity.HasIndex(e => e.OMAD);
                entity.HasIndex(e => e.ACHTraceNumber);
                entity.HasIndex(e => e.SEPAEndToEndId);
                entity.HasIndex(e => e.InternalTxnId);
                entity.HasIndex(e => e.MT103Reference);
                entity.HasIndex(e => e.PACS008MsgId);
                entity.HasIndex(e => e.TransactionStatus);
                entity.HasIndex(e => e.IsSettlementRelated);
                entity.HasIndex(e => e.IsTenderRelated);
                entity.HasIndex(e => new { e.BankCode, e.ValueDate });
                entity.HasIndex(e => new { e.AccountId, e.Direction });
                entity.HasIndex(e => new { e.Amount, e.Currency, e.ValueDate });

                entity.HasOne(e => e.Account)
                    .WithMany()
                    .HasForeignKey(e => e.AccountId)
                    .OnDelete(DeleteBehavior.Restrict);

                entity.Property(e => e.Amount).HasPrecision(18, 2);
            });

            // Status event configuration
            modelBuilder.Entity<MLGStatusEventEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EventId).IsUnique();
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.Source);
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.EventTimeUtc);
                entity.HasIndex(e => e.RawPayloadHash);
                entity.HasIndex(e => new { e.TransactionId, e.EventTimeUtc });
                entity.HasIndex(e => new { e.Source, e.EventType });

                entity.HasOne(e => e.Transaction)
                    .WithMany(t => t.StatusEvents)
                    .HasForeignKey(e => e.TransactionId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Notification configuration
            modelBuilder.Entity<MLGNotificationEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.NotificationId).IsUnique();
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.AccountId);
                entity.HasIndex(e => e.Channel);
                entity.HasIndex(e => e.NotifyTimeUtc);
                entity.HasIndex(e => e.NotifyType);
                entity.HasIndex(e => e.IsVerified);
                entity.HasIndex(e => new { e.TransactionId, e.NotifyType });
                entity.HasIndex(e => new { e.Channel, e.NotifyTimeUtc });

                entity.HasOne(e => e.Transaction)
                    .WithMany(t => t.Notifications)
                    .HasForeignKey(e => e.TransactionId)
                    .OnDelete(DeleteBehavior.SetNull);

                entity.HasOne(e => e.Account)
                    .WithMany()
                    .HasForeignKey(e => e.AccountId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // Rejection configuration
            modelBuilder.Entity<MLGRejectionEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.RejectionId).IsUnique();
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.RejectTimeUtc);
                entity.HasIndex(e => e.RejectCode);
                entity.HasIndex(e => e.Source);
                entity.HasIndex(e => e.RejectionType);
                entity.HasIndex(e => e.RawPayloadHash);
                entity.HasIndex(e => new { e.TransactionId, e.RejectTimeUtc });

                entity.HasOne(e => e.Transaction)
                    .WithMany(t => t.Rejections)
                    .HasForeignKey(e => e.TransactionId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Credit configuration
            modelBuilder.Entity<MLGCreditEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.CreditId).IsUnique();
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.CreditTimeUtc);
                entity.HasIndex(e => e.CreditType);
                entity.HasIndex(e => e.Source);
                entity.HasIndex(e => e.IsProvisional);
                entity.HasIndex(e => e.IsSuspense);
                entity.HasIndex(e => e.IsPosted);
                entity.HasIndex(e => e.IsGpiReceived);
                entity.HasIndex(e => e.RawPayloadHash);
                entity.HasIndex(e => new { e.TransactionId, e.CreditTimeUtc });
                entity.HasIndex(e => new { e.CreditType, e.CreditTimeUtc });

                entity.HasOne(e => e.Transaction)
                    .WithMany(t => t.Credits)
                    .HasForeignKey(e => e.TransactionId)
                    .OnDelete(DeleteBehavior.Cascade);

                entity.Property(e => e.CreditAmount).HasPrecision(18, 2);
            });

            // Evidence artifact configuration
            modelBuilder.Entity<MLGEvidenceArtifactEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ArtifactId).IsUnique();
                entity.HasIndex(e => e.CaseId);
                entity.HasIndex(e => e.ArtifactType);
                entity.HasIndex(e => e.Hash);
                entity.HasIndex(e => e.OmnivisionTraceId);
                entity.HasIndex(e => e.BlockchainAnchorHash);
                entity.HasIndex(e => new { e.CaseId, e.ArtifactType });

                entity.HasOne(e => e.Case)
                    .WithMany(c => c.EvidenceArtifacts)
                    .HasForeignKey(e => e.CaseId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Case configuration
            modelBuilder.Entity<MLGCaseEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.CaseId).IsUnique();
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.AccountToken);
                entity.HasIndex(e => e.ScenarioType);
                entity.HasIndex(e => e.Severity);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.ACHTraceNumber);
                entity.HasIndex(e => e.MT103Reference);
                entity.HasIndex(e => e.DetectedAt);
                entity.HasIndex(e => e.OmnivisionChainId);
                entity.HasIndex(e => new { e.BankCode, e.Severity });
                entity.HasIndex(e => new { e.ScenarioType, e.Severity });
                entity.HasIndex(e => new { e.Status, e.DetectedAt });

                entity.Property(e => e.Amount).HasPrecision(18, 2);
            });

            // Case timeline event configuration
            modelBuilder.Entity<MLGCaseTimelineEventEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EventId).IsUnique();
                entity.HasIndex(e => e.CaseId);
                entity.HasIndex(e => e.EventOrder);
                entity.HasIndex(e => e.EventTimeUtc);
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.Source);
                entity.HasIndex(e => new { e.CaseId, e.EventOrder });

                entity.HasOne(e => e.Case)
                    .WithMany(c => c.TimelineEvents)
                    .HasForeignKey(e => e.CaseId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Correlation configuration
            modelBuilder.Entity<MLGCorrelationEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.CorrelationId).IsUnique();
                entity.HasIndex(e => e.SourceTransactionId);
                entity.HasIndex(e => e.TargetTransactionId);
                entity.HasIndex(e => e.CorrelationType);
                entity.HasIndex(e => e.ConfidenceScore);
                entity.HasIndex(e => new { e.SourceTransactionId, e.TargetTransactionId }).IsUnique();

                entity.Property(e => e.ConfidenceScore).HasPrecision(5, 4);
            });

            // Ingestion job configuration
            modelBuilder.Entity<MLGIngestionJobEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.JobId).IsUnique();
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.SourceType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.StartedAt);
                entity.HasIndex(e => new { e.BankCode, e.Status });
            });

            // Detection run configuration
            modelBuilder.Entity<MLGDetectionRunEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.RunId).IsUnique();
                entity.HasIndex(e => e.DetectorType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.StartedAt);
                entity.HasIndex(e => new { e.DetectorType, e.Status });
            });
        }
    }
}

using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using MLG.AnomalyHunt.Module.Entities;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// MLG Anomaly Hunt schema — migrated from MLG.AnomalyHunt.Module's private
/// PostgreSQL schema (mlg_* tables) into the shared Fabric store under the
/// "mlg" schema. Index/relationship graph ported verbatim from
/// MLGAnomalyHuntDbContext.OnModelCreating; jsonb columns became nvarchar(max)
/// on the entities.
/// </summary>
public class MLGAccountEntityConfiguration : IEntityTypeConfiguration<MLGAccountEntity>
{
    public void Configure(EntityTypeBuilder<MLGAccountEntity> entity)
    {
        entity.ToTable("accounts", "mlg");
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
    }
}

public class MLGTransactionEntityConfiguration : IEntityTypeConfiguration<MLGTransactionEntity>
{
    public void Configure(EntityTypeBuilder<MLGTransactionEntity> entity)
    {
        entity.ToTable("transactions", "mlg");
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
    }
}

public class MLGStatusEventEntityConfiguration : IEntityTypeConfiguration<MLGStatusEventEntity>
{
    public void Configure(EntityTypeBuilder<MLGStatusEventEntity> entity)
    {
        entity.ToTable("status_events", "mlg");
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
    }
}

public class MLGNotificationEntityConfiguration : IEntityTypeConfiguration<MLGNotificationEntity>
{
    public void Configure(EntityTypeBuilder<MLGNotificationEntity> entity)
    {
        entity.ToTable("notifications", "mlg");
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
    }
}

public class MLGRejectionEntityConfiguration : IEntityTypeConfiguration<MLGRejectionEntity>
{
    public void Configure(EntityTypeBuilder<MLGRejectionEntity> entity)
    {
        entity.ToTable("rejections", "mlg");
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
    }
}

public class MLGCreditEntityConfiguration : IEntityTypeConfiguration<MLGCreditEntity>
{
    public void Configure(EntityTypeBuilder<MLGCreditEntity> entity)
    {
        entity.ToTable("credits", "mlg");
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
    }
}

public class MLGEvidenceArtifactEntityConfiguration : IEntityTypeConfiguration<MLGEvidenceArtifactEntity>
{
    public void Configure(EntityTypeBuilder<MLGEvidenceArtifactEntity> entity)
    {
        entity.ToTable("evidence_artifacts", "mlg");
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
    }
}

public class MLGCaseEntityConfiguration : IEntityTypeConfiguration<MLGCaseEntity>
{
    public void Configure(EntityTypeBuilder<MLGCaseEntity> entity)
    {
        entity.ToTable("cases", "mlg");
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
    }
}

public class MLGCaseTimelineEventEntityConfiguration : IEntityTypeConfiguration<MLGCaseTimelineEventEntity>
{
    public void Configure(EntityTypeBuilder<MLGCaseTimelineEventEntity> entity)
    {
        entity.ToTable("case_timeline_events", "mlg");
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
    }
}

public class MLGCorrelationEntityConfiguration : IEntityTypeConfiguration<MLGCorrelationEntity>
{
    public void Configure(EntityTypeBuilder<MLGCorrelationEntity> entity)
    {
        entity.ToTable("correlations", "mlg");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.CorrelationId).IsUnique();
        entity.HasIndex(e => e.SourceTransactionId);
        entity.HasIndex(e => e.TargetTransactionId);
        entity.HasIndex(e => e.CorrelationType);
        entity.HasIndex(e => e.ConfidenceScore);
        entity.HasIndex(e => new { e.SourceTransactionId, e.TargetTransactionId }).IsUnique();

        entity.Property(e => e.ConfidenceScore).HasPrecision(5, 4);
    }
}

public class MLGIngestionJobEntityConfiguration : IEntityTypeConfiguration<MLGIngestionJobEntity>
{
    public void Configure(EntityTypeBuilder<MLGIngestionJobEntity> entity)
    {
        entity.ToTable("ingestion_jobs", "mlg");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.JobId).IsUnique();
        entity.HasIndex(e => e.BankCode);
        entity.HasIndex(e => e.SourceType);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.StartedAt);
        entity.HasIndex(e => new { e.BankCode, e.Status });
    }
}

public class MLGDetectionRunEntityConfiguration : IEntityTypeConfiguration<MLGDetectionRunEntity>
{
    public void Configure(EntityTypeBuilder<MLGDetectionRunEntity> entity)
    {
        entity.ToTable("detection_runs", "mlg");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.RunId).IsUnique();
        entity.HasIndex(e => e.DetectorType);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.StartedAt);
        entity.HasIndex(e => new { e.DetectorType, e.Status });
    }
}

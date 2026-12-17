// Ledger Core schema — migrated from KoreNet.Ledger.Core's private PostgreSQL
// schema into the shared Fabric store (schema "ledger"). Table names match the
// last applied migration (20260217034509_ProductionSync_20260217) so existing
// data can be relocated under the new schema without reshaping.
//
// Provider ports:
//   jsonb            -> nvarchar(max) (scalar JSON text) / JSON-in-nvarchar(max)
//                       for primitive collections (EF Core maps List<T> to JSON)
//   timestamptz      -> datetime2 (CLR DateTime kept — DateTimeOffset would break
//                       consumers; UTC semantics are enforced by convention)
//   uuid             -> uniqueidentifier (automatic for Guid)
//   shadow FKs       -> identical EF conventions reproduce the old shadow columns
//                       (LedgerEntryId, CapitalImpactId, SentinelAlertId,
//                       AuditHashChainId)
using KoreNet.Ledger.Core.Domain;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>ledger.LedgerEntries — Three-Layer Ledger entries.</summary>
public class LedgerCoreLedgerEntryConfiguration : IEntityTypeConfiguration<LedgerEntry>
{
    public void Configure(EntityTypeBuilder<LedgerEntry> entity)
    {
        entity.ToTable("LedgerEntries", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.KoreId).IsUnique();
        entity.HasIndex(e => e.CorrelationId);
        entity.HasIndex(e => e.PromotionState);
        entity.HasIndex(e => e.Layer);
        entity.HasIndex(e => e.CreatedAtUtc);

        entity.Property(e => e.Amount).HasPrecision(28, 8);
        entity.Property(e => e.OriginalAmount).HasPrecision(28, 8);
        entity.Property(e => e.ExchangeRate).HasPrecision(18, 8);

        // jsonb -> nvarchar(max)
        entity.Property(e => e.Metadata).HasColumnType("nvarchar(max)");
    }
}

/// <summary>ledger.PromotionHistory — promotion state-machine transitions.</summary>
public class LedgerCorePromotionHistoryConfiguration : IEntityTypeConfiguration<PromotionHistoryEntry>
{
    public void Configure(EntityTypeBuilder<PromotionHistoryEntry> entity)
    {
        entity.ToTable("PromotionHistory", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.EntryId);
        entity.HasIndex(e => e.TimestampUtc);
    }
}

/// <summary>ledger.LiquidityFacilities — Infinity/Omega balance-sheet facilities.</summary>
public class LedgerCoreLiquidityFacilityConfiguration : IEntityTypeConfiguration<LiquidityFacility>
{
    public void Configure(EntityTypeBuilder<LiquidityFacility> entity)
    {
        entity.ToTable("LiquidityFacilities", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.FacilityCode).IsUnique();
        entity.HasIndex(e => e.FacilityType);
        entity.HasIndex(e => e.IsActive);

        entity.Property(e => e.TotalLimit).HasPrecision(28, 8);
        entity.Property(e => e.UtilizedAmount).HasPrecision(28, 8);
        entity.Property(e => e.SingleCounterpartyLimit).HasPrecision(28, 8);
        entity.Property(e => e.ConnectedCounterpartyLimit).HasPrecision(28, 8);
        entity.Property(e => e.DailyDrawdownLimit).HasPrecision(28, 8);
        entity.Property(e => e.CurrentDailyDrawdown).HasPrecision(28, 8);

        entity.OwnsOne(e => e.Pricing, pricing =>
        {
            pricing.Property(p => p.BaseRateValue).HasPrecision(18, 8);
            pricing.Property(p => p.SpreadBps).HasPrecision(18, 4);
            pricing.Property(p => p.CommitmentFeeBps).HasPrecision(18, 4);
            pricing.Property(p => p.UtilizationFeeBps).HasPrecision(18, 4);
            pricing.Property(p => p.UtilizationFeeThreshold).HasPrecision(18, 4);
            pricing.Property(p => p.ArrangementFee).HasPrecision(28, 8);
            pricing.Property(p => p.AnnualFacilityFee).HasPrecision(28, 8);
        });

        entity.OwnsOne(e => e.Ageing, ageing =>
        {
            ageing.Property(a => a.OverduePenaltyBps).HasPrecision(18, 4);
            ageing.OwnsMany(a => a.Buckets, bucket =>
            {
                // Owned collection split to its own table, as on PostgreSQL.
                bucket.ToTable("AgeingBucket", "ledger");
                bucket.Property(b => b.Amount).HasPrecision(28, 8);
            });
        });

        entity.HasMany(e => e.Deposits)
            .WithOne()
            .HasForeignKey(d => d.FacilityId);

        entity.HasMany(e => e.Drawdowns)
            .WithOne()
            .HasForeignKey(d => d.FacilityId);

        entity.HasMany(e => e.Exposures)
            .WithOne()
            .HasForeignKey(e => e.FacilityId);
    }
}

/// <summary>ledger.LiquidityDeposits — recognized liquidity deposits.</summary>
public class LedgerCoreRecognizedLiquidityDepositConfiguration : IEntityTypeConfiguration<RecognizedLiquidityDeposit>
{
    public void Configure(EntityTypeBuilder<RecognizedLiquidityDeposit> entity)
    {
        entity.ToTable("LiquidityDeposits", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.DepositReference).IsUnique();
        entity.HasIndex(e => e.FacilityId);
        entity.Property(e => e.Amount).HasPrecision(28, 8);
        entity.Property(e => e.InterestRate).HasPrecision(18, 8);
        entity.Property(e => e.AccruedInterest).HasPrecision(28, 8);
    }
}

/// <summary>ledger.FacilityDrawdowns — drawdown lifecycle tracking.</summary>
public class LedgerCoreFacilityDrawdownConfiguration : IEntityTypeConfiguration<FacilityDrawdown>
{
    public void Configure(EntityTypeBuilder<FacilityDrawdown> entity)
    {
        entity.ToTable("FacilityDrawdowns", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.DrawdownReference).IsUnique();
        entity.HasIndex(e => e.FacilityId);
        entity.HasIndex(e => e.Status);
        entity.Property(e => e.Amount).HasPrecision(28, 8);
        entity.Property(e => e.InterestRate).HasPrecision(18, 8);
        entity.Property(e => e.AccruedInterest).HasPrecision(28, 8);
        entity.Property(e => e.RepaidAmount).HasPrecision(28, 8);
        entity.Property(e => e.OutstandingAmount).HasPrecision(28, 8);
    }
}

/// <summary>ledger.CounterpartyExposures — per-counterparty exposure tracking.</summary>
public class LedgerCoreCounterpartyExposureConfiguration : IEntityTypeConfiguration<CounterpartyExposure>
{
    public void Configure(EntityTypeBuilder<CounterpartyExposure> entity)
    {
        entity.ToTable("CounterpartyExposures", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => new { e.FacilityId, e.CounterpartyId }).IsUnique();
        entity.Property(e => e.CurrentExposure).HasPrecision(28, 8);
        entity.Property(e => e.PotentialExposure).HasPrecision(28, 8);
        entity.Property(e => e.ExposureLimit).HasPrecision(28, 8);
        entity.Property(e => e.UtilizationPercentage).HasPrecision(18, 4);
        // ConnectedCounterpartyIds (List<string>) — jsonb/text[] -> JSON nvarchar(max)
    }
}

/// <summary>ledger.InstitutionalIdentities — Identity &amp; Mandates institutions.</summary>
public class LedgerCoreInstitutionalIdentityConfiguration : IEntityTypeConfiguration<InstitutionalIdentity>
{
    public void Configure(EntityTypeBuilder<InstitutionalIdentity> entity)
    {
        entity.ToTable("InstitutionalIdentities", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.InstitutionCode).IsUnique();
        entity.HasIndex(e => e.Lei);
        entity.HasIndex(e => e.BicCode);
        entity.HasIndex(e => e.IsActive);

        entity.HasMany(e => e.Signatories)
            .WithOne()
            .HasForeignKey(s => s.InstitutionId);

        entity.HasMany(e => e.Mandates)
            .WithOne()
            .HasForeignKey(m => m.InstitutionId);

        entity.HasMany(e => e.RoleAssignments)
            .WithOne()
            .HasForeignKey(r => r.InstitutionId);
    }
}

/// <summary>ledger.AuthorizedSignatories.</summary>
public class LedgerCoreAuthorizedSignatoryConfiguration : IEntityTypeConfiguration<AuthorizedSignatory>
{
    public void Configure(EntityTypeBuilder<AuthorizedSignatory> entity)
    {
        entity.ToTable("AuthorizedSignatories", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => new { e.InstitutionId, e.UserId }).IsUnique();
        entity.Property(e => e.SigningLimit).HasPrecision(28, 8);
    }
}

/// <summary>ledger.SigningMandates.</summary>
public class LedgerCoreSigningMandateConfiguration : IEntityTypeConfiguration<SigningMandate>
{
    public void Configure(EntityTypeBuilder<SigningMandate> entity)
    {
        entity.ToTable("SigningMandates", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.MandateCode).IsUnique();
        entity.HasIndex(e => e.InstitutionId);
        entity.Property(e => e.AmountThreshold).HasPrecision(28, 8);
        // RequiredRoles (List<InstitutionalRole>) — jsonb -> JSON nvarchar(max)
    }
}

/// <summary>ledger.SigningSessions.</summary>
public class LedgerCoreSigningSessionConfiguration : IEntityTypeConfiguration<SigningSession>
{
    public void Configure(EntityTypeBuilder<SigningSession> entity)
    {
        entity.ToTable("SigningSessions", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.SessionReference).IsUnique();
        entity.HasIndex(e => e.MandateId);
        entity.HasIndex(e => e.Status);

        entity.HasMany(e => e.Signatures)
            .WithOne()
            .HasForeignKey(s => s.SessionId);
    }
}

/// <summary>ledger.SignatureRecords.</summary>
public class LedgerCoreSignatureRecordConfiguration : IEntityTypeConfiguration<SignatureRecord>
{
    public void Configure(EntityTypeBuilder<SignatureRecord> entity)
    {
        entity.ToTable("SignatureRecords", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.SessionId);
    }
}

/// <summary>ledger.RoleAssignments.</summary>
public class LedgerCoreRoleAssignmentConfiguration : IEntityTypeConfiguration<RoleAssignment>
{
    public void Configure(EntityTypeBuilder<RoleAssignment> entity)
    {
        entity.ToTable("RoleAssignments", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => new { e.InstitutionId, e.UserId, e.Role });
        // Permissions (List<string>) — jsonb -> JSON nvarchar(max)
    }
}

/// <summary>ledger.AuditHashChains — append-only audit chains.</summary>
public class LedgerCoreAuditHashChainConfiguration : IEntityTypeConfiguration<AuditHashChain>
{
    public void Configure(EntityTypeBuilder<AuditHashChain> entity)
    {
        entity.ToTable("AuditHashChains", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.ChainId).IsUnique();
        entity.HasIndex(e => e.Layer);
        entity.HasIndex(e => e.IsActive);

        entity.HasMany(e => e.Blocks)
            .WithOne()
            .HasForeignKey(b => b.ChainId);
    }
}

/// <summary>ledger.AuditBlocks.</summary>
public class LedgerCoreAuditBlockConfiguration : IEntityTypeConfiguration<AuditBlock>
{
    public void Configure(EntityTypeBuilder<AuditBlock> entity)
    {
        entity.ToTable("AuditBlocks", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => new { e.ChainId, e.BlockNumber }).IsUnique();
        entity.HasIndex(e => e.BlockHash);

        entity.HasMany(e => e.Entries)
            .WithOne()
            .HasForeignKey(e => e.BlockId);
    }
}

/// <summary>ledger.AuditEntries — per-block audit entries.</summary>
public class LedgerCoreAuditEntryConfiguration : IEntityTypeConfiguration<AuditEntry>
{
    public void Configure(EntityTypeBuilder<AuditEntry> entity)
    {
        entity.ToTable("AuditEntries", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.BlockId);
        entity.HasIndex(e => e.KoreId);
        entity.HasIndex(e => e.EntityId);
        entity.HasIndex(e => e.ActorId);
        entity.HasIndex(e => e.TimestampUtc);
        entity.HasIndex(e => e.EntryHash);

        // jsonb -> nvarchar(max)
        entity.Property(e => e.Metadata).HasColumnType("nvarchar(max)");
    }
}

/// <summary>ledger.ChainCheckpoints.</summary>
public class LedgerCoreChainCheckpointConfiguration : IEntityTypeConfiguration<ChainCheckpoint>
{
    public void Configure(EntityTypeBuilder<ChainCheckpoint> entity)
    {
        entity.ToTable("ChainCheckpoints", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => new { e.ChainId, e.BlockNumber });
    }
}

/// <summary>ledger.SovereignRepositoryEntries.</summary>
public class LedgerCoreSovereignRepositoryEntryConfiguration : IEntityTypeConfiguration<SovereignRepositoryEntry>
{
    public void Configure(EntityTypeBuilder<SovereignRepositoryEntry> entity)
    {
        entity.ToTable("SovereignRepositoryEntries", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.EntryReference).IsUnique();
        entity.HasIndex(e => e.RepositoryId);
        entity.HasIndex(e => e.SourceChainId);
        // Tags (List<string>) — jsonb -> JSON nvarchar(max)
    }
}

/// <summary>ledger.SentinelAlerts — SIEM alerts.</summary>
public class LedgerCoreSentinelAlertConfiguration : IEntityTypeConfiguration<SentinelAlert>
{
    public void Configure(EntityTypeBuilder<SentinelAlert> entity)
    {
        entity.ToTable("SentinelAlerts", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.AlertReference).IsUnique();
        entity.HasIndex(e => e.AlertType);
        entity.HasIndex(e => e.Severity);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.CreatedAtUtc);

        entity.Property(e => e.Amount).HasPrecision(28, 8);
        // AffectedKoreIds, Tags (List<string>) — jsonb -> JSON nvarchar(max)
    }
}

/// <summary>ledger.AlertEvidence.</summary>
public class LedgerCoreAlertEvidenceConfiguration : IEntityTypeConfiguration<AlertEvidence>
{
    public void Configure(EntityTypeBuilder<AlertEvidence> entity)
    {
        entity.ToTable("AlertEvidence", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.AlertId);
    }
}

/// <summary>ledger.SoarActions.</summary>
public class LedgerCoreSoarActionConfiguration : IEntityTypeConfiguration<SoarAction>
{
    public void Configure(EntityTypeBuilder<SoarAction> entity)
    {
        entity.ToTable("SoarActions", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.AlertId);
        entity.HasIndex(e => e.Status);
    }
}

/// <summary>ledger.SentinelDetectionRules.</summary>
public class LedgerCoreSentinelDetectionRuleConfiguration : IEntityTypeConfiguration<SentinelDetectionRule>
{
    public void Configure(EntityTypeBuilder<SentinelDetectionRule> entity)
    {
        entity.ToTable("SentinelDetectionRules", "ledger");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.RuleId).IsUnique();
        entity.HasIndex(e => e.IsEnabled);
        // AutomatedActions (List<SoarActionType>), NotificationChannels (List<string>)
        // — jsonb -> JSON nvarchar(max)
    }
}

// ── Navigation-discovered entities (no DbSet on the old LedgerDbContext either).
// They were separate tables under the module schema on PostgreSQL; pin them to
// the same names/schema here so the shared model stays faithful. ────────────

/// <summary>ledger.CapitalImpact — RWA/capital assessment per ledger entry.</summary>
public class LedgerCoreCapitalImpactConfiguration : IEntityTypeConfiguration<CapitalImpact>
{
    public void Configure(EntityTypeBuilder<CapitalImpact> entity)
    {
        entity.ToTable("CapitalImpact", "ledger");
        entity.HasKey(e => e.Id);
    }
}

/// <summary>ledger.StressTestResult.</summary>
public class LedgerCoreStressTestResultConfiguration : IEntityTypeConfiguration<StressTestResult>
{
    public void Configure(EntityTypeBuilder<StressTestResult> entity)
    {
        entity.ToTable("StressTestResult", "ledger");
        entity.HasKey(e => e.Id);
    }
}

/// <summary>ledger.EntryApproval.</summary>
public class LedgerCoreEntryApprovalConfiguration : IEntityTypeConfiguration<EntryApproval>
{
    public void Configure(EntityTypeBuilder<EntryApproval> entity)
    {
        entity.ToTable("EntryApproval", "ledger");
        entity.HasKey(e => e.Id);
    }
}

/// <summary>ledger.AuditRecord — per-entry audit trail.</summary>
public class LedgerCoreAuditRecordConfiguration : IEntityTypeConfiguration<AuditRecord>
{
    public void Configure(EntityTypeBuilder<AuditRecord> entity)
    {
        entity.ToTable("AuditRecord", "ledger");
        entity.HasKey(e => e.Id);
    }
}

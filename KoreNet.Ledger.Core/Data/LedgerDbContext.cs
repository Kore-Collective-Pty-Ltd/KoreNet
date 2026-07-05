using Microsoft.EntityFrameworkCore;
using KoreNet.Ledger.Core.Domain;

namespace KoreNet.Ledger.Core.Data;

public class LedgerDbContext : DbContext
{
    public LedgerDbContext(DbContextOptions<LedgerDbContext> options) : base(options)
    {
    }

    public DbSet<LedgerEntry> LedgerEntries { get; set; } = null!;
    public DbSet<PromotionHistoryEntry> PromotionHistory { get; set; } = null!;
    public DbSet<LiquidityFacility> LiquidityFacilities { get; set; } = null!;
    public DbSet<RecognizedLiquidityDeposit> LiquidityDeposits { get; set; } = null!;
    public DbSet<FacilityDrawdown> FacilityDrawdowns { get; set; } = null!;
    public DbSet<CounterpartyExposure> CounterpartyExposures { get; set; } = null!;
    public DbSet<InstitutionalIdentity> InstitutionalIdentities { get; set; } = null!;
    public DbSet<AuthorizedSignatory> AuthorizedSignatories { get; set; } = null!;
    public DbSet<SigningMandate> SigningMandates { get; set; } = null!;
    public DbSet<SigningSession> SigningSessions { get; set; } = null!;
    public DbSet<SignatureRecord> SignatureRecords { get; set; } = null!;
    public DbSet<RoleAssignment> RoleAssignments { get; set; } = null!;
    public DbSet<AuditHashChain> AuditHashChains { get; set; } = null!;
    public DbSet<AuditBlock> AuditBlocks { get; set; } = null!;
    public DbSet<AuditEntry> AuditEntries { get; set; } = null!;
    public DbSet<ChainCheckpoint> ChainCheckpoints { get; set; } = null!;
    public DbSet<SovereignRepositoryEntry> SovereignRepositoryEntries { get; set; } = null!;
    public DbSet<SentinelAlert> SentinelAlerts { get; set; } = null!;
    public DbSet<AlertEvidence> AlertEvidence { get; set; } = null!;
    public DbSet<SoarAction> SoarActions { get; set; } = null!;
    public DbSet<SentinelDetectionRule> SentinelDetectionRules { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        ConfigureLedgerEntries(modelBuilder);
        ConfigureLiquidityFacilities(modelBuilder);
        ConfigureInstitutionalIdentities(modelBuilder);
        ConfigureAuditHashChains(modelBuilder);
        ConfigureSentinelAlerts(modelBuilder);
    }

    private static void ConfigureLedgerEntries(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<LedgerEntry>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.KoreId).IsUnique();
            entity.HasIndex(e => e.CorrelationId);
            entity.HasIndex(e => e.PromotionState);
            entity.HasIndex(e => e.Layer);
            entity.HasIndex(e => e.CreatedAtUtc);
            
            entity.Property(e => e.Amount).HasPrecision(28, 8);
            entity.Property(e => e.OriginalAmount).HasPrecision(28, 8);
            entity.Property(e => e.ExchangeRate).HasPrecision(18, 8);
            
            entity.Property(e => e.Metadata)
                .HasColumnType("jsonb");
        });

        modelBuilder.Entity<PromotionHistoryEntry>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.EntryId);
            entity.HasIndex(e => e.TimestampUtc);
        });
    }

    private static void ConfigureLiquidityFacilities(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<LiquidityFacility>(entity =>
        {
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
        });

        modelBuilder.Entity<RecognizedLiquidityDeposit>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.DepositReference).IsUnique();
            entity.HasIndex(e => e.FacilityId);
            entity.Property(e => e.Amount).HasPrecision(28, 8);
            entity.Property(e => e.InterestRate).HasPrecision(18, 8);
            entity.Property(e => e.AccruedInterest).HasPrecision(28, 8);
        });

        modelBuilder.Entity<FacilityDrawdown>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.DrawdownReference).IsUnique();
            entity.HasIndex(e => e.FacilityId);
            entity.HasIndex(e => e.Status);
            entity.Property(e => e.Amount).HasPrecision(28, 8);
            entity.Property(e => e.InterestRate).HasPrecision(18, 8);
            entity.Property(e => e.AccruedInterest).HasPrecision(28, 8);
            entity.Property(e => e.RepaidAmount).HasPrecision(28, 8);
            entity.Property(e => e.OutstandingAmount).HasPrecision(28, 8);
        });

        modelBuilder.Entity<CounterpartyExposure>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => new { e.FacilityId, e.CounterpartyId }).IsUnique();
            entity.Property(e => e.CurrentExposure).HasPrecision(28, 8);
            entity.Property(e => e.PotentialExposure).HasPrecision(28, 8);
            entity.Property(e => e.ExposureLimit).HasPrecision(28, 8);
            entity.Property(e => e.UtilizationPercentage).HasPrecision(18, 4);
        });
    }

    private static void ConfigureInstitutionalIdentities(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<InstitutionalIdentity>(entity =>
        {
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
        });

        modelBuilder.Entity<AuthorizedSignatory>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => new { e.InstitutionId, e.UserId }).IsUnique();
            entity.Property(e => e.SigningLimit).HasPrecision(28, 8);
        });

        modelBuilder.Entity<SigningMandate>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.MandateCode).IsUnique();
            entity.HasIndex(e => e.InstitutionId);
            entity.Property(e => e.AmountThreshold).HasPrecision(28, 8);
            
            entity.Property(e => e.RequiredRoles)
                .HasColumnType("jsonb");
        });

        modelBuilder.Entity<SigningSession>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.SessionReference).IsUnique();
            entity.HasIndex(e => e.MandateId);
            entity.HasIndex(e => e.Status);
            
            entity.HasMany(e => e.Signatures)
                .WithOne()
                .HasForeignKey(s => s.SessionId);
        });

        modelBuilder.Entity<SignatureRecord>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.SessionId);
        });

        modelBuilder.Entity<RoleAssignment>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => new { e.InstitutionId, e.UserId, e.Role });
            
            entity.Property(e => e.Permissions)
                .HasColumnType("jsonb");
        });
    }

    private static void ConfigureAuditHashChains(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<AuditHashChain>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.ChainId).IsUnique();
            entity.HasIndex(e => e.Layer);
            entity.HasIndex(e => e.IsActive);
            
            entity.HasMany(e => e.Blocks)
                .WithOne()
                .HasForeignKey(b => b.ChainId);
        });

        modelBuilder.Entity<AuditBlock>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => new { e.ChainId, e.BlockNumber }).IsUnique();
            entity.HasIndex(e => e.BlockHash);
            
            entity.HasMany(e => e.Entries)
                .WithOne()
                .HasForeignKey(e => e.BlockId);
        });

        modelBuilder.Entity<AuditEntry>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.BlockId);
            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.EntityId);
            entity.HasIndex(e => e.ActorId);
            entity.HasIndex(e => e.TimestampUtc);
            entity.HasIndex(e => e.EntryHash);
            
            entity.Property(e => e.Metadata)
                .HasColumnType("jsonb");
        });

        modelBuilder.Entity<ChainCheckpoint>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => new { e.ChainId, e.BlockNumber });
        });

        modelBuilder.Entity<SovereignRepositoryEntry>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.EntryReference).IsUnique();
            entity.HasIndex(e => e.RepositoryId);
            entity.HasIndex(e => e.SourceChainId);
            
            entity.Property(e => e.Tags)
                .HasColumnType("jsonb");
        });
    }

    private static void ConfigureSentinelAlerts(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SentinelAlert>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.AlertReference).IsUnique();
            entity.HasIndex(e => e.AlertType);
            entity.HasIndex(e => e.Severity);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.CreatedAtUtc);
            
            entity.Property(e => e.Amount).HasPrecision(28, 8);
            
            entity.Property(e => e.AffectedKoreIds)
                .HasColumnType("jsonb");
                
            entity.Property(e => e.Tags)
                .HasColumnType("jsonb");
        });

        modelBuilder.Entity<AlertEvidence>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.AlertId);
        });

        modelBuilder.Entity<SoarAction>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.AlertId);
            entity.HasIndex(e => e.Status);
        });

        modelBuilder.Entity<SentinelDetectionRule>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.RuleId).IsUnique();
            entity.HasIndex(e => e.IsEnabled);
        });
    }
}

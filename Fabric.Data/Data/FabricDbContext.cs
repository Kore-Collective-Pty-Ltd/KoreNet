using Fabric.Data.Entities;

using System;
using System.Linq;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data.Models;

namespace Fabric.Data.Data
{
    public class FabricDbContext : DbContext
    {
        public FabricDbContext(DbContextOptions<FabricDbContext> opts) : base(opts) { }
        public DbSet<VaultRecord> Vaults { get; set; }
        public DbSet<IdentityRecord> Identities { get; set; }
        public DbSet<ValueRecord> Values { get; set; }
        public DbSet<SequenceRecord> Sequences { get; set; }
        public DbSet<BankAccountPairing> BankAccountPairings { get; set; }
        public DbSet<KoreIdType> KoreIdTypes { get; set; }
        public DbSet<KoreTreasury> KoreTreasuries { get; set; }
        public DbSet<KoreNetwork> KoreNetworks { get; set; }
        public DbSet<KoreNetworkCurrent> KoreNetworkCurrents { get; set; }
        public DbSet<KoreCurrency> KoreCurrencies { get; set; }
        public DbSet<ULLSnapshotEntity> ULLSnapshots { get; set; }
        public DbSet<StagedTransactionEntity> StagedTransactions { get; set; }
        public DbSet<SettlementTransactionEntity> SettlementTransactions { get; set; }

        public DbSet<KoreSequence> KoreSequences { get; set; }
        public DbSet<KoreGuidRegistry> KoreGuidRegistry { get; set; }
        public DbSet<TreasuryPidCode> TreasuryPidCodes { get; set; }

        public DbSet<ProductionUserRecord> ProductionUsers { get; set; }
        public DbSet<UserMigrationHistoryRecord> UserMigrationHistory { get; set; }
        public DbSet<MigrationNotificationRecord> MigrationNotifications { get; set; }

        public DbSet<TreasuryRecipient> TreasuryRecipients { get; set; }
        public DbSet<TreasuryReservation> TreasuryReservations { get; set; }
        public DbSet<TreasuryTransfer> TreasuryTransfers { get; set; }

        public DbSet<CardRecord> CardRecords { get; set; }
        public DbSet<CardVaultPairing> CardVaultPairings { get; set; }
        public DbSet<CardTransaction> CardTransactions { get; set; }

        public DbSet<CISRecord> CISRecords { get; set; }
        public DbSet<CISOfficerRecord> CISOfficers { get; set; }
        public DbSet<CISDocumentRecord> CISDocuments { get; set; }
        public DbSet<CISBiometricRecord> CISBiometrics { get; set; }
        public DbSet<ULLComplianceBroadcastEntity> ULLComplianceBroadcasts { get; set; }
        public DbSet<UccFilingRecord> UccFilings { get; set; }

        public DbSet<NostroAccountEntity> NostroAccounts { get; set; }
        public DbSet<NostroPaymentAuthorizationEntity> NostroPaymentAuthorizations { get; set; }
        public DbSet<NostroTransactionEntity> NostroTransactions { get; set; }
        public DbSet<VaultForcedCreditEntity> VaultForcedCredits { get; set; }

        protected override void OnModelCreating(ModelBuilder model)
        {
            model.Entity<SequenceRecord>()
                 .HasKey(s => new { s.Type, s.MonthYear });

            model.Entity<VaultRecord>()
                .HasKey(v => v.Id);

            model.Entity<VaultRecord>()
                .Property(v => v.Id)
                .HasMaxLength(34);

            model.Entity<VaultRecord>()
                .Property(e => e.AuthorizedSigners)
                .HasConversion(
                    v => string.Join(',', v),
                    v => v.Split(',', StringSplitOptions.RemoveEmptyEntries))
                .Metadata.SetValueComparer(new Microsoft.EntityFrameworkCore.ChangeTracking.ValueComparer<string[]>(
                    (c1, c2) => c1.SequenceEqual(c2),
                    c => c.Aggregate(0, (a, v) => HashCode.Combine(a, v.GetHashCode())),
                    c => c.ToArray()));

            model.Entity<VaultRecord>()
                .Property(e => e.PairedWallets)
                .HasConversion(
                    v => string.Join(',', v),
                    v => v.Split(',', StringSplitOptions.RemoveEmptyEntries))
                .Metadata.SetValueComparer(new Microsoft.EntityFrameworkCore.ChangeTracking.ValueComparer<string[]>(
                    (c1, c2) => c1.SequenceEqual(c2),
                    c => c.Aggregate(0, (a, v) => HashCode.Combine(a, v.GetHashCode())),
                    c => c.ToArray()));

            model.Entity<VaultRecord>()
                .Property(e => e.IssuedCards)
                .HasConversion(
                    v => string.Join(',', v),
                    v => v.Split(',', StringSplitOptions.RemoveEmptyEntries))
                .Metadata.SetValueComparer(new Microsoft.EntityFrameworkCore.ChangeTracking.ValueComparer<string[]>(
                    (c1, c2) => c1.SequenceEqual(c2),
                    c => c.Aggregate(0, (a, v) => HashCode.Combine(a, v.GetHashCode())),
                    c => c.ToArray()));

            model.Entity<VaultRecord>()
                .Property(e => e.Jurisdiction)
                .HasConversion(
                    v => v.HasValue ? v.Value.ToString() : null,
                    v => string.IsNullOrEmpty(v) ? (JurisdictionType?)null : 
                         (Enum.GetNames(typeof(JurisdictionType)).Any(name => string.Equals(name, v, StringComparison.OrdinalIgnoreCase)) ? 
                          Enum.Parse<JurisdictionType>(v, true) : (JurisdictionType?)null));

            model.Entity<BankAccountPairing>()
                .HasKey(b => b.Id);

            model.Entity<BankAccountPairing>()
                .Property(b => b.Id)
                .HasMaxLength(34);

            model.Entity<BankAccountPairing>()
                .Property(b => b.VaultId)
                .HasMaxLength(34);

            model.Entity<BankAccountPairing>()
                .Property(e => e.AuthorizedSigners)
                .HasConversion(
                    v => string.Join(',', v),
                    v => v.Split(',', StringSplitOptions.RemoveEmptyEntries))
                .Metadata.SetValueComparer(new Microsoft.EntityFrameworkCore.ChangeTracking.ValueComparer<string[]>(
                    (c1, c2) => c1.SequenceEqual(c2),
                    c => c.Aggregate(0, (a, v) => HashCode.Combine(a, v.GetHashCode())),
                    c => c.ToArray()));

            model.Entity<BankAccountPairing>()
                .HasOne(b => b.Vault)
                .WithMany()
                .HasForeignKey(b => b.VaultId);

            model.Entity<IdentityRecord>()
                .HasKey(i => i.Id);

            model.Entity<IdentityRecord>()
                .Property(i => i.Id)
                .HasMaxLength(34);

            model.Entity<KoreGuidRegistry>()
                .HasKey(k => k.DisplayId);

            model.Entity<KoreGuidRegistry>()
                .Property(k => k.DisplayId)
                .HasMaxLength(34);

            model.Entity<KoreSequence>()
                 .HasKey(s => new { s.MonthYear, s.CurrentType, s.Treasury, s.Network, s.Currency });

            model.Entity<VaultRecord>()
                .ToTable(v => v.HasCheckConstraint("CK_Vault_Limits_Positive",
                    "WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0"));

            model.Entity<BankAccountPairing>()
                .ToTable(b => b.HasCheckConstraint("CK_Banking_Features_Valid",
                    "EscrowEnabled IN (0,1) AND LedgerSyncEnabled IN (0,1) AND STPEnabled IN (0,1)"));

            model.Entity<VaultRecord>()
                .ToTable(v => v.HasCheckConstraint("CK_Vault_Amount_Ceiling",
                    "WeeklyLimit <= 10000000 AND DailyLimit <= 2000000"));
            model.Entity<ULLSnapshotEntity>(b =>
            {
                b.HasKey(e => e.Id);
                b.Property(p => p.UllValue).HasPrecision(38, 18);
                b.Property(p => p.Aggregated).HasPrecision(38, 18);
            });

            model.Entity<TreasuryPidCode>()
                .HasKey(t => t.Id);

            model.Entity<TreasuryPidCode>()
                .Property(t => t.Id)
                .HasMaxLength(34);

            model.Entity<ProductionUserRecord>()
                .HasKey(p => p.UserId);

            model.Entity<ProductionUserRecord>()
                .HasIndex(p => p.Username)
                .IsUnique();

            model.Entity<ProductionUserRecord>()
                .HasIndex(p => p.SandboxUserId);

            model.Entity<ProductionUserRecord>()
                .HasIndex(p => p.AssociatedVaultId);

            model.Entity<UserMigrationHistoryRecord>()
                .HasKey(m => m.Id);

            model.Entity<UserMigrationHistoryRecord>()
                .HasIndex(m => m.MigrationId);

            model.Entity<UserMigrationHistoryRecord>()
                .HasIndex(m => new { m.SandboxUserId, m.ProductionUserId });

            model.Entity<MigrationNotificationRecord>()
                .HasKey(n => n.Id);

            model.Entity<MigrationNotificationRecord>()
                .HasIndex(n => n.MigrationId);

            model.Entity<MigrationNotificationRecord>()
                .HasIndex(n => new { n.Status, n.CreatedAt });

            model.Entity<CardRecord>()
                .ToTable("CardRecords")
                .HasKey(c => c.Id);
            
            model.Entity<CardRecord>()
                .Property(c => c.Id)
                .HasColumnName("Id");

            model.Entity<CardRecord>()
                .HasIndex(c => c.CardNumberHash)
                .IsUnique();

            model.Entity<CardRecord>()
                .HasIndex(c => c.VaultId);

            model.Entity<CardVaultPairing>()
                .ToTable("CardVaultPairings")
                .HasKey(p => p.Id);

            model.Entity<CardVaultPairing>()
                .HasIndex(p => p.CardId);

            model.Entity<CardVaultPairing>()
                .HasIndex(p => p.VaultId);

            model.Entity<CardVaultPairing>()
                .HasIndex(p => new { p.CardId, p.VaultId });

            model.Entity<CardTransaction>()
                .ToTable("CardTransactions")
                .HasKey(t => t.Id);

            model.Entity<CardTransaction>()
                .Property(t => t.Id)
                .HasMaxLength(34);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.CardId);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.VaultId);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.SettlementId);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.TransactionStatus);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.CreatedAt);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasKey(b => b.Id);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.BroadcastId)
                .IsUnique();

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.EntityId);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.Timestamp);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => new { b.EntityId, b.Timestamp });

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.KYCStatus);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.AMLStatus);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.OFACScreeningStatus);

            model.Entity<UccFilingRecord>()
                .HasKey(u => u.Id);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.VaultId);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.FilingNumber);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.Status);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.VerificationStatus);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => new { u.VaultId, u.Status });

            model.Entity<UccFilingRecord>()
                .HasOne(u => u.Vault)
                .WithMany()
                .HasForeignKey(u => u.VaultId)
                .OnDelete(DeleteBehavior.Restrict);

            model.Entity<UccFilingRecord>()
                .Property(u => u.CollateralValue)
                .HasPrecision(38, 2);

            model.Entity<UccFilingRecord>()
                .Property(u => u.M1Value)
                .HasPrecision(38, 2);

            model.Entity<UccFilingRecord>()
                .Property(u => u.M0Value)
                .HasPrecision(38, 2);

            model.Entity<UccFilingRecord>()
                .Property(u => u.M00Value)
                .HasPrecision(38, 2);

            model.Entity<NostroAccountEntity>()
                .HasKey(n => n.NostroAccountId);

            model.Entity<NostroAccountEntity>()
                .HasIndex(n => n.VaultId);

            model.Entity<NostroAccountEntity>()
                .HasIndex(n => n.SwiftCode);

            model.Entity<NostroAccountEntity>()
                .HasIndex(n => new { n.VaultId, n.Currency });

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasKey(a => a.AuthorizationId);

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasIndex(a => a.NostroAccountId);

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasIndex(a => new { a.VaultId, a.IsActive });

            model.Entity<NostroTransactionEntity>()
                .HasKey(t => t.TransactionId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.PaymentId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.UETR);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.SourceVaultId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.TargetNostroAccountId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.Status);

            model.Entity<VaultForcedCreditEntity>()
                .HasKey(f => f.Id);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.VaultId);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.CorrelationId)
                .IsUnique();

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Uetr);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Status);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Classification);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.CreatedAt);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.TargetBankName);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Currency);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => new { f.VaultId, f.Status });

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => new { f.CreatedAt, f.Status });

            model.Entity<VaultForcedCreditEntity>()
                .Property(f => f.Amount)
                .HasPrecision(18, 2);
        }
    }
}

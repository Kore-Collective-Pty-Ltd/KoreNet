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

        public DbSet<CreditLineEntity> CreditLines { get; set; }
        public DbSet<CreditLineTransactionEntity> CreditLineTransactions { get; set; }

        public DbSet<AuditVisibilityRepairEntity> AuditVisibilityRepairs { get; set; }

        public DbSet<KoreIdAnchorEntity> KoreIdAnchors { get; set; }
        public DbSet<BeneficiaryEntity> Beneficiaries { get; set; }
        public DbSet<AuditLedgerReAnchorEntity> AuditLedgerReAnchors { get; set; }

                public DbSet<KRPTTriggerEntity> KRPTTriggers { get; set; }
                public DbSet<KRPTEventEntity> KRPTEvents { get; set; }
                public DbSet<KRPTQueueEntity> KRPTQueue { get; set; }
                public DbSet<KRPTArchiveEntity> KRPTArchive { get; set; }
                public DbSet<SentinelOperatorEntity> SentinelOperators { get; set; }
                public DbSet<AuditSentinelOperatorEntity> AuditSentinelOperators { get; set; }

                // Sentinel Live Monitor entities (per 06_Sentinel_Live_Monitor.txt blueprint)
                public DbSet<SentinelLiveMonitorStateEntity> SentinelLiveMonitorStates { get; set; }
                public DbSet<SentinelLiveMonitorAlertEntity> SentinelLiveMonitorAlerts { get; set; }
                public DbSet<SentinelLiveMonitorArtifactEntity> SentinelLiveMonitorArtifacts { get; set; }
                public DbSet<SentinelLiveMonitorRecoveryEntity> SentinelLiveMonitorRecoveries { get; set; }
                public DbSet<SentinelLiveMonitorDownstreamSystemEntity> SentinelLiveMonitorDownstreamSystems { get; set; }
                public DbSet<SentinelLiveMonitorAuthorityChainLinkEntity> SentinelLiveMonitorAuthorityChainLinks { get; set; }

                // Treasury Ops Contact Register entities
                public DbSet<TreasuryOpsContactEntity> TreasuryOpsContacts { get; set; }
                public DbSet<TreasuryOpsOutreachEntity> TreasuryOpsOutreachLogs { get; set; }

                // Bond management entities
                public DbSet<BondRecord> BondRecords { get; set; }

                // Crypto wallet and transaction entities
                public DbSet<CryptoWalletRecord> CryptoWallets { get; set; }
                public DbSet<CryptoTransactionRecord> CryptoTransactions { get; set; }
                public DbSet<CryptoBalanceRecord> CryptoBalances { get; set; }
                public DbSet<CryptoDepositAddressRecord> CryptoDepositAddresses { get; set; }
                public DbSet<CryptoExchangeQuoteRecord> CryptoExchangeQuotes { get; set; }
                public DbSet<CryptoStakingRecord> CryptoStakingRecords { get; set; }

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
                .HasColumnType("text[]");

            model.Entity<VaultRecord>()
                .Property(e => e.PairedWallets)
                .HasColumnType("text[]");

            model.Entity<VaultRecord>()
                .Property(e => e.IssuedCards)
                .HasColumnType("text[]");

            model.Entity<VaultRecord>()
                .Property(e => e.IntegrationTags)
                .HasColumnType("text[]");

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
                .HasColumnType("text")
                .HasConversion(
                    v => string.Join(",", v),
                    v => string.IsNullOrEmpty(v) ? Array.Empty<string>() : v.Split(',', StringSplitOptions.RemoveEmptyEntries));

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

            // AuditVisibilityRepair configuration
            model.Entity<AuditVisibilityRepairEntity>()
                .HasKey(a => a.Id);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.RepairJobId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.TargetEntityId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.KoreId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.Uetr);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.BankCode);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.CreatedAt);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.IdempotencyKey)
                .IsUnique()
                .HasFilter("[idempotency_key] IS NOT NULL");

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => new { a.TargetEntityType, a.TargetEntityId });

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => new { a.OperationType, a.CreatedAt });

            model.Entity<AuditVisibilityRepairEntity>()
                .Property(a => a.Amount)
                .HasPrecision(18, 2);

            // KoreIdAnchor configuration
            model.Entity<KoreIdAnchorEntity>()
                .HasKey(k => k.Id);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.KoreId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.VaultId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.LedgerAccountId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.BeneficiaryId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.Uetr);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.Mt103Reference);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.Iso20022MsgId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.PaymentId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.AnchorStatus);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.CreatedAt);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => new { k.KoreId, k.VaultId });

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => new { k.Uetr, k.KoreId });

            model.Entity<KoreIdAnchorEntity>()
                .Property(k => k.Amount)
                .HasPrecision(18, 2);

            // Beneficiary configuration
            model.Entity<BeneficiaryEntity>()
                .HasKey(b => b.Id);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.BeneficiaryId)
                .IsUnique();

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.BeneficiaryName);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.AccountNumber);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.Iban);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.SwiftCode);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.KoreId);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.VaultId);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.KycStatus);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.AmlStatus);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.IsActive);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.CreatedAt);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.CountryCode);

            // AuditLedgerReAnchor configuration
            model.Entity<AuditLedgerReAnchorEntity>()
                .HasKey(a => a.Id);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.ReanchorJobId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.SourceTable);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.SourceRecordId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.KoreId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.BeneficiaryId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.Uetr);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.AnomalyType);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.Success);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.CreatedAt);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.IdempotencyKey)
                .IsUnique()
                .HasFilter("[idempotency_key] IS NOT NULL");

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => new { a.SourceTable, a.SourceRecordId });

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => new { a.OperationType, a.CreatedAt });

            model.Entity<AuditLedgerReAnchorEntity>()
                .Property(a => a.Amount)
                .HasPrecision(18, 2);

            // KRPTTrigger configuration
            model.Entity<KRPTTriggerEntity>()
                .HasKey(k => k.Id);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.TriggerId)
                .IsUnique();

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.Name);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.TriggerType);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.VaultId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.EnvironmentId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.IncidentId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.SentinelOperatorId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.IsActive);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.IsArchived);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.CreatedAt);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => new { k.IsActive, k.IsArchived });

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => new { k.VaultId, k.IsActive });

            // KRPTEvent configuration
            model.Entity<KRPTEventEntity>()
                .HasKey(e => e.Id);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.EventId)
                .IsUnique();

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.TriggerId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.EventType);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.VaultId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.EnvironmentId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.IncidentId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.SentinelOperatorId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.Status);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.IsArchived);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.RaisedAtUtc);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.CreatedAt);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => new { e.TriggerId, e.Status });

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => new { e.IsArchived, e.RaisedAtUtc });

            // KRPTQueue configuration
            model.Entity<KRPTQueueEntity>()
                .HasKey(q => q.Id);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.QueueItemId)
                .IsUnique();

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.TriggerId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.EventId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.ActionType);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.Priority);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.VaultId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.EnvironmentId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.SentinelOperatorId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.Status);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.IsArchived);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.ScheduledAt);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.CreatedAt);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => new { q.Status, q.Priority, q.ScheduledAt });

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => new { q.IsArchived, q.Status });

            // KRPTArchive configuration
            model.Entity<KRPTArchiveEntity>()
                .HasKey(a => a.Id);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.ArchiveId)
                .IsUnique();

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.OriginalId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.OriginalRecordId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.RecordType);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.TriggerId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.EventId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.QueueItemId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.EnvironmentId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.SentinelOperatorId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.ArchiveCategory);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.ArchivedAt);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.CleanupJobId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => new { a.RecordType, a.ArchivedAt });

            // SentinelOperator configuration
            model.Entity<SentinelOperatorEntity>()
                .HasKey(s => s.Id);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.OperatorId)
                .IsUnique();

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.OperatorName);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.Email);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.OperatorType);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.Role);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.KoreIdentityId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.AzurePrincipalId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.AppRegistrationId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.ServicePrincipalId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.IsActive);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.IsAuthorized);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.IsCanonicalAllowed);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.CreatedAt);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => new { s.IsActive, s.IsAuthorized });

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => new { s.Role, s.IsActive });

            // AuditSentinelOperator configuration
            model.Entity<AuditSentinelOperatorEntity>()
                .HasKey(a => a.Id);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.AuditId)
                .IsUnique();

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.PruneJobId);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.OperatorId);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.OperatorName);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.ActionType);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.PerformedBy);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.Success);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.IsDryRun);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.CreatedAt);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => new { a.OperatorId, a.ActionType });

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => new { a.PruneJobId, a.CreatedAt });

            // Sentinel Live Monitor State configuration
            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasKey(s => s.Id);

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.StateId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.Timestamp);

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.HealthStatus);

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.MonitorMode);

            // Sentinel Live Monitor Alert configuration
            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasKey(a => a.Id);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.AlertId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.Condition);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.IsActive);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.CorrelationId);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.RaisedAt);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => new { a.Condition, a.IsActive });

            // Sentinel Live Monitor Artifact configuration
            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasKey(a => a.Id);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.ArtifactId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.ArtifactType);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.CorrelationId);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.CollectedAt);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => new { a.ArtifactType, a.CollectedAt });

            // Sentinel Live Monitor Recovery configuration
            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasKey(r => r.Id);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.RecoveryId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.TriggeringCondition);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.Status);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.TriggeringAlertId);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.StartedAt);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => new { r.TriggeringCondition, r.Status });

            // Sentinel Live Monitor Downstream System configuration
            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasKey(d => d.Id);

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => d.SystemId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => d.Status);

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => d.IsActive);

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => new { d.Status, d.IsActive });

            // Sentinel Live Monitor Authority Chain Link configuration
            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasKey(l => l.Id);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => l.ChainId);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => l.Authority);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => l.IsValid);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => new { l.ChainId, l.Position })
                .IsUnique();

            // Treasury Ops Contact Register configuration
            model.Entity<TreasuryOpsContactEntity>()
                .HasKey(c => c.ContactId);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.Country);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.InstitutionName);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.SwiftCode);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.Status);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.ContactType);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.OpsRiskFlag);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => new { c.Country, c.InstitutionName });

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => new { c.Country, c.Status });

            // Treasury Ops Outreach Log configuration
            model.Entity<TreasuryOpsOutreachEntity>()
                .HasKey(o => o.OutreachId);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.ContactId);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.Country);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.InstitutionName);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.RequestType);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.Status);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.PriorityLevel);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.ResponseDeadline);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.SlaBreached);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => new { o.Country, o.Status });

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => new { o.RequestType, o.Status });

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => new { o.ContactId, o.CreatedAt });

            // BondRecord configuration
            model.Entity<BondRecord>()
                .HasKey(b => b.Id);

            model.Entity<BondRecord>()
                .HasIndex(b => b.BondId)
                .IsUnique();

            model.Entity<BondRecord>()
                .HasIndex(b => b.BondType);

            model.Entity<BondRecord>()
                .HasIndex(b => b.Beneficiary);

            model.Entity<BondRecord>()
                .HasIndex(b => b.Counterparty);

            model.Entity<BondRecord>()
                .HasIndex(b => b.Status);

            model.Entity<BondRecord>()
                .HasIndex(b => b.IsActive);

            model.Entity<BondRecord>()
                .HasIndex(b => b.VaultId);

            model.Entity<BondRecord>()
                .HasIndex(b => b.MaturityDate);

            model.Entity<BondRecord>()
                .HasIndex(b => new { b.Status, b.IsActive });

            model.Entity<BondRecord>()
                .HasIndex(b => new { b.Beneficiary, b.Status });

            model.Entity<BondRecord>()
                .Property(b => b.FaceValue)
                .HasPrecision(18, 2);

            model.Entity<BondRecord>()
                .Property(b => b.LloydsCoverageAmount)
                .HasPrecision(18, 2);

            model.Entity<BondRecord>()
                .Property(b => b.LloydsMaxValue)
                .HasPrecision(18, 2);

            model.Entity<BondRecord>()
                .Property(b => b.BinanceCurrentPrice)
                .HasPrecision(18, 8);

            model.Entity<BondRecord>()
                .Property(b => b.BinanceVolume24h)
                .HasPrecision(18, 2);

            // CryptoWalletRecord configuration
            model.Entity<CryptoWalletRecord>()
                .HasKey(w => w.Id);

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.WalletId)
                .IsUnique();

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.UserId);

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.VaultId);

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.Status);

            // CryptoTransactionRecord configuration
            model.Entity<CryptoTransactionRecord>()
                .HasKey(t => t.Id);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.TransactionId)
                .IsUnique();

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.TxHash);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.WalletId);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.Status);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.CreatedAt);

            model.Entity<CryptoTransactionRecord>()
                .Property(t => t.Amount)
                .HasPrecision(28, 18);

            model.Entity<CryptoTransactionRecord>()
                .Property(t => t.Fee)
                .HasPrecision(28, 18);

            // CryptoBalanceRecord configuration
            model.Entity<CryptoBalanceRecord>()
                .HasKey(b => b.Id);

            model.Entity<CryptoBalanceRecord>()
                .HasIndex(b => new { b.WalletId, b.Symbol })
                .IsUnique();

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.TotalBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.AvailableBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.PendingBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.StakedBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.UsdValue)
                .HasPrecision(18, 2);

            // CryptoDepositAddressRecord configuration
            model.Entity<CryptoDepositAddressRecord>()
                .HasKey(a => a.Id);

            model.Entity<CryptoDepositAddressRecord>()
                .HasIndex(a => a.WalletId);

            model.Entity<CryptoDepositAddressRecord>()
                .HasIndex(a => a.Address);

            model.Entity<CryptoDepositAddressRecord>()
                .HasIndex(a => new { a.WalletId, a.Network });

            // CryptoExchangeQuoteRecord configuration
            model.Entity<CryptoExchangeQuoteRecord>()
                .HasKey(q => q.Id);

            model.Entity<CryptoExchangeQuoteRecord>()
                .HasIndex(q => q.QuoteId)
                .IsUnique();

            model.Entity<CryptoExchangeQuoteRecord>()
                .HasIndex(q => q.Status);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.FromAmount)
                .HasPrecision(28, 18);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.ToAmount)
                .HasPrecision(28, 18);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.ExchangeRate)
                .HasPrecision(28, 18);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.Fee)
                .HasPrecision(28, 18);

            // CryptoStakingRecord configuration
            model.Entity<CryptoStakingRecord>()
                .HasKey(s => s.Id);

            model.Entity<CryptoStakingRecord>()
                .HasIndex(s => s.StakingId)
                .IsUnique();

            model.Entity<CryptoStakingRecord>()
                .HasIndex(s => s.WalletId);

            model.Entity<CryptoStakingRecord>()
                .HasIndex(s => s.Status);

            model.Entity<CryptoStakingRecord>()
                .Property(s => s.Amount)
                .HasPrecision(28, 18);

            model.Entity<CryptoStakingRecord>()
                .Property(s => s.Apy)
                .HasPrecision(10, 4);

            model.Entity<CryptoStakingRecord>()
                .Property(s => s.RewardsEarned)
                .HasPrecision(28, 18);
        }
    }
}

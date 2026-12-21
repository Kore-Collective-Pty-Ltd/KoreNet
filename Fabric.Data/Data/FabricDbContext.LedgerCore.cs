using KoreNet.Ledger.Core.Domain;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── Ledger Core domain (migrated from KoreNet.Ledger.Core private schema)
        // DbSet names match the original LedgerDbContext members so the
        // KoreNet.Ledger.Core.Data.LedgerDbContext facade (which derives from
        // FabricDbContext) exposes the identical API surface to repositories.
        public DbSet<LedgerEntry> LedgerEntries { get; set; }
        public DbSet<PromotionHistoryEntry> PromotionHistory { get; set; }
        public DbSet<LiquidityFacility> LiquidityFacilities { get; set; }
        public DbSet<RecognizedLiquidityDeposit> LiquidityDeposits { get; set; }
        public DbSet<FacilityDrawdown> FacilityDrawdowns { get; set; }
        public DbSet<CounterpartyExposure> CounterpartyExposures { get; set; }
        public DbSet<InstitutionalIdentity> InstitutionalIdentities { get; set; }
        public DbSet<AuthorizedSignatory> AuthorizedSignatories { get; set; }
        public DbSet<SigningMandate> SigningMandates { get; set; }
        public DbSet<SigningSession> SigningSessions { get; set; }
        public DbSet<SignatureRecord> SignatureRecords { get; set; }
        public DbSet<RoleAssignment> RoleAssignments { get; set; }
        public DbSet<AuditHashChain> AuditHashChains { get; set; }
        public DbSet<AuditBlock> AuditBlocks { get; set; }
        public DbSet<AuditEntry> AuditEntries { get; set; }
        public DbSet<ChainCheckpoint> ChainCheckpoints { get; set; }
        public DbSet<SovereignRepositoryEntry> SovereignRepositoryEntries { get; set; }
        public DbSet<SentinelAlert> SentinelAlerts { get; set; }
        public DbSet<AlertEvidence> AlertEvidence { get; set; }
        public DbSet<SoarAction> SoarActions { get; set; }
        public DbSet<SentinelDetectionRule> SentinelDetectionRules { get; set; }
    }
}

using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── KoreVault Credit Reconciliation domain (migrated from the module's
        //    private PostgreSQL schema into the shared Fabric store) ───────────
        // DbSet names are CreditRecon-prefixed: the shared context already has
        // DbSet<VaultBalance> VaultBalances (core schema) and blockchain-monitor
        // sets converging from other modules. Tables: korevault schema.
        public DbSet<CreditReconBlockchainTransaction> CreditReconBlockchainTransactions => Set<CreditReconBlockchainTransaction>();
        public DbSet<CreditReconAudit> CreditReconAudits => Set<CreditReconAudit>();
        public DbSet<CreditReconVaultBalance> CreditReconVaultBalances => Set<CreditReconVaultBalance>();
        public DbSet<CreditReconReport> CreditReconReports => Set<CreditReconReport>();
    }
}

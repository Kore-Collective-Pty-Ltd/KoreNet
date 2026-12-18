using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── KoreNet.API domain (migrated from KoreNetDbContext private schema) ──
        // NOTE: OpenBankingLinkedAccounts is named to avoid colliding with the
        // pre-existing LinkedBankAccounts DbSet (LinkedBankAccountEntity).
        public DbSet<EscrowSettlementEntity> EscrowSettlements { get; set; }
        public DbSet<TransactionErrorLog> TransactionErrorLogs { get; set; }
        public DbSet<BankConsent> BankConsents { get; set; }
        public DbSet<OpenBankingLinkedAccount> OpenBankingLinkedAccounts { get; set; }

        // BIC Directory — full global SWIFT BIC directory (~45,000 banks)
        public DbSet<BicDirectoryEntity> BicDirectory { get; set; }
        public DbSet<BankDeploymentEntity> BankDeployments { get; set; }
        public DbSet<GlobalDeploymentRunEntity> GlobalDeploymentRuns { get; set; }
        public DbSet<OpenBankingPayment> OpenBankingPayments { get; set; }
    }
}

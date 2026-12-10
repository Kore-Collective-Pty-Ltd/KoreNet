using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── AccountsOrchestrator domain (migrated from KoreNet.AccountsOrchestrator.Module private schema) ──
        public DbSet<BankCaseEntity> BankCases { get; set; }
        public DbSet<BankCaseLockEntity> BankCaseLocks { get; set; }
    }
}

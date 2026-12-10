using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── CryptoHostService domain ─────────────────────────────────────────
        // CryptoHostService.Module introduces no module-private entities: it
        // consumes the existing shared crypto sets declared in FabricDbContext.cs
        // (CryptoWallets, CryptoTransactions, CryptoBalances,
        // CryptoDepositAddresses, CryptoExchangeQuotes, CryptoStakingRecords).
        // The module was migrated off the PostgreSQL provider onto AddFabricData
        // (SQL Server) only — no new DbSets are contributed here.
    }
}

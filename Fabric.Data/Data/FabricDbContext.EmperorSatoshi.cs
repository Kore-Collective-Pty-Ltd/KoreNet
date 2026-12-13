using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── EmperorSatoshi domain ────────────────────────────────────────────
        // EmperorSatoshi.Module is a read-only observability surface over the
        // S.A.T.O.S.H.I. Settlement Engine sets already declared in
        // FabricDbContext.cs (SatoshiSettlementTransactions,
        // SatoshiSettlementEvents, SatoshiIdempotencyCache — entities live in
        // Fabric.Data/Entities/SatoshiSettlementEntities.cs). It contributes no
        // new DbSets; the module was migrated off the PostgreSQL provider onto
        // AddFabricData (SQL Server) only.
    }
}

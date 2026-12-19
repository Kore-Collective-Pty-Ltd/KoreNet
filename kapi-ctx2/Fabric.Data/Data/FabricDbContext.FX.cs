using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── FX domain (migrated from FX.Module private schema) ────────────────
        public DbSet<FXQuoteEntity> FxQuotes { get; set; }
        public DbSet<FXOrderEntity> FxOrders { get; set; }
        public DbSet<FXHedgeEntity> FxHedges { get; set; }
    }
}

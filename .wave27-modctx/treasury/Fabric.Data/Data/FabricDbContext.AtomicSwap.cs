using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── AtomicSwap domain — durable swap attempt records ─────────────────
        public DbSet<AtomicSwapRecordEntity> AtomicSwapRecords { get; set; }
    }
}

using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── FastPass domain (migrated from FastPass.Module private schema) ──
        public DbSet<SettlementInstruction> FastPassInstructions { get; set; }
        public DbSet<TransitEnvelope> FastPassTransitLog { get; set; }
    }
}

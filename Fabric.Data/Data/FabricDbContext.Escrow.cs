using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── Escrow domain (migrated from Escrow.Module private schema) ────────
        public DbSet<EscrowEntity> Escrows { get; set; }
        public DbSet<ConditionEntity> Conditions { get; set; }
        public DbSet<SignatureEntity> Signatures { get; set; }
        public DbSet<DisputeEntity> Disputes { get; set; }
        public DbSet<AnchorEntity> Anchors { get; set; }
    }
}

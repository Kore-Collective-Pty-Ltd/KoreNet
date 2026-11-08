using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    /// <summary>
    /// Shared SQL-backed escrow entities. The escrow module accesses these via
    /// FabricDbContext; the presence of rows is not evidence of bank funding.
    /// </summary>
    public partial class FabricDbContext
    {
        public DbSet<EscrowEntity> Escrows { get; set; } = null!;
        public DbSet<ConditionEntity> Conditions { get; set; } = null!;
        public DbSet<SignatureEntity> Signatures { get; set; } = null!;
        public DbSet<DisputeEntity> Disputes { get; set; } = null!;
        public DbSet<AnchorEntity> Anchors { get; set; } = null!;
    }
}

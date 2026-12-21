using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── EternalDragon domain (migrated from EternalDragon.Module private schema) ──
        public DbSet<ChronicleEntry> EternalDragonChronicles { get; set; }
        public DbSet<DoctrineDocument> EternalDragonDoctrines { get; set; }
        public DbSet<ContinuityCustodian> EternalDragonCustodians { get; set; }
    }
}

using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── Block07 domain (migrated from Block07.Module private schema) ────
        public DbSet<ExtinguishmentRecord> Extinguishments { get; set; }
    }
}

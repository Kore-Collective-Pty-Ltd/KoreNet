using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── BRYAN domain (migrated from BRYAN.Module's private store) ──
        public DbSet<BryanRiskScoreEntity> BryanRiskScores { get; set; }
    }
}

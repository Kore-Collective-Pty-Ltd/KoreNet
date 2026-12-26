using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── EternalGateway domain (migrated from EternalGateway.Module private schema) ──
        public DbSet<SovereignTreaty> EternalGatewayTreaties { get; set; }
        public DbSet<TreatySignature> EternalGatewayTreatySignatures { get; set; }
        public DbSet<SovereignParticipant> EternalGatewayParticipants { get; set; }
        public DbSet<SovereignProductEntitlement> EternalGatewayProductEntitlements { get; set; }
    }
}

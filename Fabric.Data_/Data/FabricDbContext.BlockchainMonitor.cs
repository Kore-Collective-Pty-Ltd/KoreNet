using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── BlockchainMonitor domain (migrated from BlockchainMonitor.Module's private "blockchainmonitor" schema) ──
        // DbSet names are module-prefixed: "Chains"/"Alerts"/"AlertRules" are too
        // generic for the shared context and would collide with other fold-ins.
        public DbSet<ChainConfigEntity> BlockchainMonitorChains { get; set; }
        public DbSet<WatchedAddressEntity> BlockchainMonitorWatchedAddresses { get; set; }
        public DbSet<AlertEntity> BlockchainMonitorAlerts { get; set; }
        public DbSet<AlertRuleEntity> BlockchainMonitorAlertRules { get; set; }
    }
}

using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Backward-compatibility shim. The Payment Finality persistence model has
    /// been folded into the shared <see cref="FabricDbContext"/> (SQL Server,
    /// schema "finality" — entities in Fabric.Data/Data/Models, configuration in
    /// Fabric.Data/Data/Configuration/PaymentFinalityConfigurations.cs).
    /// Keeps the legacy type name and DbSet aliases so services, the design-time
    /// migration snapshot and DI registrations keep compiling unchanged.
    /// </summary>
    public class PaymentFinalityDbContext : FabricDbContext
    {
        public PaymentFinalityDbContext(DbContextOptions<PaymentFinalityDbContext> options)
            : base(options)
        {
        }

        /// <summary>Alias for the shared <c>FinalityReconciliationRecords</c> set.</summary>
        public DbSet<ReconciliationRecordEntity> ReconciliationRecords => Set<ReconciliationRecordEntity>();

        /// <summary>Alias for the shared <c>FinalitySentinelAlerts</c> set.</summary>
        public new DbSet<FinalitySentinelAlertEntity> SentinelAlerts => Set<FinalitySentinelAlertEntity>();
    }
}

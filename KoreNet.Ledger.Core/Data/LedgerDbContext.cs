using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Ledger.Core.Data;

/// <summary>
/// Ledger Core persistence facade over the shared <see cref="FabricDbContext"/>.
///
/// The module's private PostgreSQL schema was migrated into the shared Fabric
/// store (schema "ledger"): entity types live in
/// Fabric.Data/Data/Models/LedgerCoreEntities.cs (original
/// KoreNet.Ledger.Core.Domain namespace preserved), fluent configuration in
/// Fabric.Data/Data/Configuration/LedgerCoreConfigurations.cs, and the DbSets in
/// Fabric.Data/Data/FabricDbContext.LedgerCore.cs.
///
/// This class intentionally keeps the historical public API surface —
/// repositories, services, the design-time factory, the EF health check and any
/// external consumers keep injecting <c>LedgerDbContext</c> and reading the same
/// DbSet names, while every query is served by the SQL Server-backed shared
/// context model.
/// </summary>
public class LedgerDbContext : FabricDbContext
{
    public LedgerDbContext(DbContextOptions<LedgerDbContext> options)
        : base(options)
    {
    }
}

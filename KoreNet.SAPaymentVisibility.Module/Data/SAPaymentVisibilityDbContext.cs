using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.SAPaymentVisibility.Module.Data;

/// <summary>
/// SA Payment Visibility persistence facade over the shared
/// <see cref="FabricDbContext"/>.
///
/// The module's private PostgreSQL "sa_visibility" schema was migrated into the
/// shared Fabric store: entity types live in
/// Fabric.Data/Data/Models/SAPaymentVisibilityEntities.cs (original
/// KoreNet.SAPaymentVisibility.Module.Models namespace preserved), fluent
/// configuration in Fabric.Data/Data/Configuration/SAPaymentVisibilityConfigurations.cs
/// (same table names + "sa_visibility" schema), and the DbSets in
/// Fabric.Data/Data/FabricDbContext.SAPaymentVisibility.cs.
///
/// This class intentionally keeps the historical public API surface — services,
/// the controller and Program.cs keep injecting
/// <c>SAPaymentVisibilityDbContext</c> and reading the same DbSet names, while
/// every query is served by the SQL Server-backed shared context model.
/// </summary>
public class SAPaymentVisibilityDbContext : FabricDbContext
{
    public SAPaymentVisibilityDbContext(DbContextOptions<SAPaymentVisibilityDbContext> options)
        : base(options)
    {
    }
}

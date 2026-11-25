using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using PaymentFinality.Module.Services;
using KoreNet.Common.Persistence;

namespace PaymentFinality.Module.Data
{
    /// <summary>
    /// Design-time factory for PaymentFinalityDbContext.
    /// Used by EF Core tools for migrations.
    /// </summary>
    public class PaymentFinalityDbContextFactory : IDesignTimeDbContextFactory<PaymentFinalityDbContext>
    {
        public PaymentFinalityDbContext CreateDbContext(string[] args)
        {
            var optionsBuilder = new DbContextOptionsBuilder<PaymentFinalityDbContext>();

            // The shared resolver selects the configured SQL Server target and
            // fails closed if no supported connection is configured. Do not
            // supply a legacy positional connection argument that it ignores.
            optionsBuilder.UseKoreDb(null, csName: "PaymentFinality", sqlserver: sqlserverOptions =>
            {
                sqlserverOptions.MigrationsHistoryTable("__EFMigrationsHistory", "finality");
            });

            return new PaymentFinalityDbContext(optionsBuilder.Options);
        }
    }
}

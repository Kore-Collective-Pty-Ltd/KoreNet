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

            // Resolve the centrally governed SQL Server target; no legacy fallback.
            optionsBuilder.UseKoreDb(null, sqlserver: sqlserverOptions =>
            {
                sqlserverOptions.MigrationsHistoryTable("__EFMigrationsHistory", "finality");
            });

            return new PaymentFinalityDbContext(optionsBuilder.Options);
        }
    }
}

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

            // Design-time tooling requires an explicit SQL Server target.
            var connectionString = Environment.GetEnvironmentVariable("PAYMENT_FINALITY_DB_CONNECTION")
                ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                ?? throw new InvalidOperationException("An explicit Payment Finality SQL Server connection is required.");

            optionsBuilder.UseKoreDb(connectionString, sqlserver: sqlserverOptions =>
            {
                sqlserverOptions.MigrationsHistoryTable("__EFMigrationsHistory", "finality");
            });

            return new PaymentFinalityDbContext(optionsBuilder.Options);
        }
    }
}

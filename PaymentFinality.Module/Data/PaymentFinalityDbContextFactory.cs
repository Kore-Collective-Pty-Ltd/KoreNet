using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using PaymentFinality.Module.Services;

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
            
            // Design-time migrations require an explicit connection string from
            // the environment. No production host/credential defaults are
            // embedded in source.
            var connectionString = Environment.GetEnvironmentVariable("PAYMENT_FINALITY_DB_CONNECTION")
                ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                ?? throw new InvalidOperationException(
                    "Set PAYMENT_FINALITY_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF design-time tools.");
            
            optionsBuilder.UseNpgsql(connectionString, npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "finality");
            });

            return new PaymentFinalityDbContext(optionsBuilder.Options);
        }
    }
}

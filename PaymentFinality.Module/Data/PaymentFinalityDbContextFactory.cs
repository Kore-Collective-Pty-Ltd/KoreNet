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
            
            // Use PostgreSQL for design-time migrations
            // Connection string is for design-time only; production uses Azure Key Vault
            var connectionString = Environment.GetEnvironmentVariable("PAYMENT_FINALITY_DB_CONNECTION")
                ?? KoreDb.ResolveConnectionString(null, "FabricSqlDb");
            
            optionsBuilder.UseKoreDb(connectionString, npgsql: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "finality");
            }, sqlserver: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "finality");
            });

            return new PaymentFinalityDbContext(optionsBuilder.Options);
        }
    }
}

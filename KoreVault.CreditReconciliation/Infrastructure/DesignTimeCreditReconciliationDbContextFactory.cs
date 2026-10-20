using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreVault.CreditReconciliation.Infrastructure;

public class DesignTimeCreditReconciliationDbContextFactory : IDesignTimeDbContextFactory<CreditReconciliationDbContext>
{
    public CreditReconciliationDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<CreditReconciliationDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("CREDIT_RECONCILIATION_DB_CONNECTION")
            ?? "Server=localhost,1433;Database=korenet_credit_reconciliation;User Id=sa;Password=DevPassword123!;Encrypt=False";
        optionsBuilder.UseKoreDb(connectionString);
        return new CreditReconciliationDbContext(optionsBuilder.Options);
    }
}
